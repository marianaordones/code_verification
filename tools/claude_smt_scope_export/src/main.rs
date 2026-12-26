//! Bounded public-API export from the pinned SMT Scope library.
use std::{cell::RefCell, collections::{HashMap, HashSet}, env, fmt, fs};
use std::fmt::Write as _;
use petgraph::{visit::EdgeRef, Direction};
use serde_json::{json, Value};
use smt_scope::{Z3Parser, LogParser};
use smt_scope::analysis::{InstGraph, QuantifierAnalysis, RedundancyAnalysis, ProblemBehaviours};
use smt_scope::analysis::raw::NodeKind;
use smt_scope::display_with::{DisplayConfiguration, DisplayCtxt, DisplayWithCtxt, SymbolReplacement};
use smt_scope::formatter::TermDisplayContext;

// Stop formatting at the budget instead of first expanding the entire term DAG.
struct LimitedText { text: String, truncated: bool }
impl fmt::Write for LimitedText {
    fn write_str(&mut self, text: &str) -> fmt::Result {
        let remaining = 4096usize.saturating_sub(self.text.len());
        if text.len() <= remaining {
            self.text.push_str(text);
            return Ok(());
        }
        let mut end = remaining;
        while !text.is_char_boundary(end) { end -= 1; }
        self.text.push_str(&text[..end]);
        self.truncated = true;
        Err(fmt::Error)
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().collect();
    if args.len() < 3 || args.len() > 4 {
        return Err("Usage: scope-feedback-export trace output [--without-behaviours]".into());
    }
    let skip_behaviours = args.get(3).is_some_and(|arg| arg == "--without-behaviours");
    let (_, parser) = Z3Parser::from_file(&args[1]).map_err(|e| format!("{e:?}"))?;
    let mut parser = parser.process_all().map_err(|e| format!("{e:?}"))?;
    let redundancy = RedundancyAnalysis::new(&parser);
    let mut graph = InstGraph::new_lite(&parser).map_err(|e| format!("{e:?}"))?;
    eprintln!("[scope] parsed and built graph");
    let behaviours = if skip_behaviours { None } else {
        let loops = graph.search_matching_loops(&mut parser);
        Some(ProblemBehaviours::find(loops, &redundancy))
    };
    eprintln!("[scope] behaviour analysis completed or skipped");
    let quant_info = QuantifierAnalysis::new(&parser, &graph);
    eprintln!("[scope] dependency costs computed");

    let source_quants: HashSet<_> = parser.quantifiers().iter_enumerated().filter_map(|(i,q)| {
        let name = q.kind.user_name().map(|name| parser[name].to_string()).unwrap_or_default();
        (name.contains("candidate") || name.contains("original")).then_some(i)
    }).collect();
    let mut selected_profiles: Vec<_> = quant_info.iter_enumerated().collect();
    selected_profiles.sort_by(|a,b| {
        (!source_quants.contains(&a.0.quant)).cmp(&(!source_quants.contains(&b.0.quant)))
            .then_with(|| b.1.costs.total_cmp(&a.1.costs))
    });
    let profiles_found = selected_profiles.len();
    selected_profiles.truncate(256);
    let selected_quants: HashSet<_> = selected_profiles.iter().map(|(q,_)| q.quant).collect();
    let display = TermDisplayContext::s_expression();
    let ctxt = DisplayCtxt { parser: &parser, config: DisplayConfiguration {
        replace_symbols: SymbolReplacement::None, ast_depth_limit: nonmax::NonMaxU32::new(12).map(Into::into),
        ..Default::default()
    }, term_display: &display };
    let term_cache: RefCell<HashMap<smt_scope::items::TermIdx, String>> = RefCell::new(HashMap::new());
    let term = |t: smt_scope::items::TermIdx| {
        if let Some(text) = term_cache.borrow().get(&t) { return text.clone(); }
        let mut output = LimitedText { text: String::new(), truncated: false };
        let _ = write!(&mut output, "{}", t.with(&ctxt));
        if output.truncated { output.text.push_str("... [rendering truncated]"); }
        term_cache.borrow_mut().insert(t, output.text.clone());
        output.text
    };
    let quants: Vec<Value> = parser.quantifiers().iter_enumerated()
        .filter(|(i,_)| selected_quants.contains(i)).map(|(i,q)| json!({
            "id":format!("{i:?}"), "formula":term(q.term),
            "name":q.kind.user_name().map(|name|parser[name].to_string()), "native":q
        })).collect();
    let mut counts = HashMap::new();
    let instances: Vec<Value> = parser.instantiations_data().filter(|d| {
        let Some(q) = d.match_.kind.quant_idx() else { return false; };
        if !selected_quants.contains(&q) { return false; }
        let count = counts.entry(q).or_insert(0);
        if *count >= 3 { return false; }
        *count += 1;
        true
    }).map(|d| json!({
        "id":format!("{:?}", d.iidx), "quantifier":d.match_.kind.quant_idx().map(|q|format!("{q:?}")),
        "bindings":d.match_.kind.bound_terms(|e|term(parser[e].owner), term),
        "trigger":d.match_.kind.quant_pat().and_then(|q|parser.get_pattern(q)).map(term),
        "body":parser.get_instantiation_body(d.iidx).map(term),
        "matching":d.match_, "instance":d.inst,
        "matched_terms":d.match_.blamed.iter().map(|b|term(parser[b.enode].owner)).collect::<Vec<_>>()
    })).collect();
    let profiles: Vec<Value> = selected_profiles.iter().map(|(q, info)| {
        let red = &redundancy.per_quant[*q];
        let count = red.unique_count()+red.redundant_count();
        json!({"quantifier":format!("{:?}",q.quant), "pattern":format!("{:?}",q.pat),
            "instances":count,"unique_instances":red.unique_count(),"redundant_instances":red.redundant_count(),
            "unique_matching_inputs":red.unique_inputs(),"input_multiplicativity":red.input_multiplicativity(),
            "total_cost":info.costs,"average_cost":if count>0 {Some(info.costs/count as f64)}else{None}})
    }).collect();
    let problems: Vec<Value> = behaviours.iter().flat_map(|b|b.errors.iter().chain(b.warnings.iter())).take(256)
        .map(|b|json!({"kind":b.kind_str(),"detail":b.detail(),"suspicious":b.sus,
            "quantifiers":b.quant_pats(&parser,&graph).iter().map(|q|format!("{:?}",q.quant)).collect::<Vec<_>>()
        })).collect();

    let selected_instances: HashSet<_> = instances.iter().filter_map(|i| i["id"].as_str()).collect();
    let seeds: Vec<_> = graph.raw.graph.node_indices().filter(|i| {
        matches!(graph.raw.graph[*i].kind(), NodeKind::Instantiation(x)
            if selected_instances.contains(format!("{x:?}").as_str()))
    }).collect();
    let mut kept_nodes: HashSet<_> = seeds.iter().copied().collect();
    let mut kept_edges = HashSet::new();
    for seed in seeds {
        let mut frontier = HashSet::from([seed]);
        let mut local_edges = HashSet::new();
        for _ in 0..2 {
            let mut following = HashSet::new();
            for node in frontier {
                let edges = graph.raw.graph.edges_directed(node, Direction::Incoming)
                    .chain(graph.raw.graph.edges_directed(node, Direction::Outgoing));
                for edge in edges {
                    if local_edges.len() >= 24 || kept_edges.len() >= 4096 { break; }
                    local_edges.insert(edge.id());
                    kept_edges.insert(edge.id());
                    following.extend([edge.source(), edge.target()]);
                }
            }
            frontier = following.difference(&kept_nodes).copied().collect();
            kept_nodes.extend(following);
        }
    }
    let nodes: Vec<Value> = graph.raw.graph.node_indices().filter(|i|kept_nodes.contains(i)).map(|i| {
        let node = &graph.raw.graph[i];
        let (kind, reference, expression) = match node.kind() {
            NodeKind::Instantiation(x) => ("instantiation",format!("{x:?}"),None),
            NodeKind::ENode(x) => ("term",format!("{x:?}"),Some(term(parser[*x].owner))),
            NodeKind::Proof(x) => ("proof",format!("{x:?}"),Some(term(parser[*x].result))),
            NodeKind::TransEquality(x) => {
                let (a,b) = parser.from_to(*x);
                ("equality",format!("{x:?}"),Some(format!("(= {} {})",term(parser[a].owner),term(parser[b].owner))))
            },
            other => ("equality_or_search",format!("{other:?}"),None)
        };
        json!({"id":format!("n{}",i.index()),"kind":kind,"reference":reference,"expression":expression,
            "native_kind":format!("{:?}",node.kind())})
    }).collect();
    let edges: Vec<Value> = graph.raw.graph.edge_references().filter(|e|kept_edges.contains(&e.id())).map(|e|json!({
        "from":format!("n{}",e.source().index()),"to":format!("n{}",e.target().index()),
        "kind":format!("{:?}",e.weight())})).collect();

    let all_proofs: Vec<_> = parser.proofs().iter_enumerated().collect();
    let proof_map: HashMap<_,_> = all_proofs.iter().map(|(i,p)|(format!("{i:?}"),*p)).collect();
    let mut selected_proofs = HashSet::new();
    for (i,_) in all_proofs.iter().rev().take(256) {
        let mut todo = vec![format!("{i:?}")];
        let mut closure = HashSet::new();
        let mut complete = true;
        while let Some(key) = todo.pop() {
            if closure.contains(&key) { continue; }
            let Some(proof) = proof_map.get(&key) else { complete=false; break; };
            if closure.len() >= 128 { complete=false; break; }
            todo.extend(proof.prerequisites.iter().map(|x|format!("{x:?}")));
            closure.insert(key);
        }
        if complete && selected_proofs.union(&closure).count() <= 2048 { selected_proofs.extend(closure); }
    }
    let proofs: Vec<Value> = all_proofs.iter().filter(|(i,_)|selected_proofs.contains(&format!("{i:?}")))
        .map(|(i,p)|json!({"id":format!("{i:?}"),"rule":format!("{:?}",p.kind),"result":term(p.result),
            "frame":format!("{:?}",p.frame),
            "prerequisites":p.prerequisites.iter().map(|x|format!("{x:?}")).collect::<Vec<_>>()
        })).collect();
    eprintln!("[scope] bounded evidence rendered");
    let errors = parser.errors();
    let output = json!({"schema":"smt-scope-export-v1", "quantifiers":quants,"instances":instances,
        "profiles":profiles,"behaviours":problems,"nodes":nodes,"edges":edges,"proofs":proofs,
        "behaviour_analysis":if skip_behaviours {"unavailable_after_processing_timeout"} else {"completed"},
        "rendering":{"byte_limit":4096,"ast_depth_limit":12,"expressions_may_be_abbreviated":true},
        "native_counts":{"profiles":profiles_found,"proofs":all_proofs.len(),
            "nodes":graph.raw.graph.node_count(),"edges":graph.raw.graph.edge_count()},
        "export_limits":{"profiles":256,"instances_per_quantifier":3,"edges":4096,
            "proof_roots":256,"proof_closure":128,"proof_steps":2048},
        "parser_errors":{"match":errors.match_error_count,"matches":errors.match_count,
            "transitive":errors.trans_error_count,"transitive_total":errors.trans_count}});
    fs::write(&args[2], serde_json::to_vec(&output)?)?;
    Ok(())
}
