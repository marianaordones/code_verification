//! Public SMT Scope APIs, pinned by scripts/cluster/setup_smt_scope.sh.
use std::{env, fs};
use serde_json::{json, Value};
use petgraph::visit::EdgeRef;
use smt_scope::{Z3Parser, LogParser};
use smt_scope::analysis::{InstGraph, QuantifierAnalysis, RedundancyAnalysis, ProblemBehaviours};
use smt_scope::display_with::{DisplayConfiguration, DisplayCtxt, DisplayWithCtxt, SymbolReplacement};
use smt_scope::formatter::TermDisplayContext;
use smt_scope::analysis::raw::NodeKind;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().collect();
    if args.len() != 3 { return Err("Usage: scope-feedback-export trace.log export.json".into()); }
    let (_, parser) = Z3Parser::from_file(&args[1]).map_err(|e| format!("{e:?}"))?;
    let mut parser = parser.process_all().map_err(|e| format!("{e:?}"))?;
    let redundancy = RedundancyAnalysis::new(&parser);
    let mut graph = InstGraph::new_lite(&parser).map_err(|e| format!("{e:?}"))?;
    let loops = graph.search_matching_loops(&mut parser);
    let behaviours = ProblemBehaviours::find(loops, &redundancy);
    let quant_info = QuantifierAnalysis::new(&parser, &graph);
    let display = TermDisplayContext::s_expression();
    let ctxt = DisplayCtxt { parser: &parser, config: DisplayConfiguration {
        replace_symbols: SymbolReplacement::None, ..Default::default()
    }, term_display: &display };
    let term = |t: smt_scope::items::TermIdx| format!("{}", t.with(&ctxt));
    let quants: Vec<Value> = parser.quantifiers().iter_enumerated().map(|(i,q)| {
        json!({"id":format!("{i:?}"), "formula":term(q.term),
            "name":q.kind.user_name().map(|name|parser[name].to_string()), "native":q})
    }).collect();
    let instances: Vec<Value> = parser.instantiations_data().map(|d| json!({
        "id":format!("{:?}", d.iidx), "quantifier":d.match_.kind.quant_idx().map(|q|format!("{q:?}")),
        "bindings":d.match_.kind.bound_terms(|e|term(parser[e].owner), term),
        "trigger":d.match_.kind.quant_pat().and_then(|q|parser.get_pattern(q)).map(term),
        "body":parser.get_instantiation_body(d.iidx).map(term),
        "matching":d.match_, "instance":d.inst,
        "matched_terms":d.match_.blamed.iter().map(|b|term(parser[b.enode].owner)).collect::<Vec<_>>()
    })).collect();
    let profiles: Vec<Value> = quant_info.iter_enumerated().map(|(q, info)| {
        let red = &redundancy.per_quant[q];
        let count = red.unique_count()+red.redundant_count();
        json!({"quantifier":format!("{:?}",q.quant), "pattern":format!("{:?}",q.pat),
            "instances":count,"unique_instances":red.unique_count(),"redundant_instances":red.redundant_count(),
            "unique_matching_inputs":red.unique_inputs(),"input_multiplicativity":red.input_multiplicativity(),
            "total_cost":info.costs,"average_cost":if count>0 {Some(info.costs/count as f64)}else{None}})
    }).collect();
    let problems: Vec<Value> = behaviours.errors.iter().chain(behaviours.warnings.iter()).map(|b|json!({
        "kind":b.kind_str(),"detail":b.detail(),"suspicious":b.sus,
        "quantifiers":b.quant_pats(&parser,&graph).iter().map(|q|format!("{:?}",q.quant)).collect::<Vec<_>>()
    })).collect();
    let nodes: Vec<Value> = graph.raw.graph.node_indices().map(|i| {
        let node = &graph.raw.graph[i];
        let (kind, reference, expression) = match node.kind() {
            NodeKind::Instantiation(x) => ("instantiation",format!("{x:?}"),None),
            NodeKind::ENode(x) => ("term",format!("{x:?}"),Some(term(parser[*x].owner))),
            NodeKind::Proof(x) => ("proof",format!("{x:?}"),Some(term(parser[*x].result))),
            NodeKind::TransEquality(x) => {
                let (a,b) = parser.from_to(*x);
                ("equality",format!("{x:?}"),Some(format!("(= {} {})",term(parser[a].owner),term(parser[b].owner))))
            },
            other => ("equality_or_search",format!("{other:?}"),None),
        };
        json!({"id":format!("n{}",i.index()),"kind":kind,"reference":reference,"expression":expression,
            "native_kind":format!("{:?}",node.kind())})
    }).collect();
    let edges: Vec<Value> = graph.raw.graph.edge_references().map(|e|json!({
        "from":format!("n{}",e.source().index()),"to":format!("n{}",e.target().index()),
        "kind":format!("{:?}",e.weight())})).collect();
    let proofs: Vec<Value> = parser.proofs().iter_enumerated().map(|(i,p)|json!({
        "id":format!("{i:?}"),"rule":format!("{:?}",p.kind),"result":term(p.result),
        "frame":format!("{:?}",p.frame),
        "prerequisites":p.prerequisites.iter().map(|x|format!("{x:?}")).collect::<Vec<_>>()
    })).collect();
    let errors = parser.errors();
    let output = json!({"schema":"smt-scope-export-v1","quantifiers":quants,"instances":instances,
        "profiles":profiles,"behaviours":problems,"nodes":nodes,"edges":edges,"proofs":proofs,
        "parser_errors":{"match":errors.match_error_count,"matches":errors.match_count,
            "transitive":errors.trans_error_count,"transitive_total":errors.trans_count}});
    fs::write(&args[2], serde_json::to_vec(&output)?)?;
    Ok(())
}
