//! Headless metrics from upstream SMT Scope; no graph serialization or LLM calls.
use std::{collections::HashMap, env, fmt, fs, time::Instant};
use std::fmt::Write as _;
use serde_json::{json, Value};
use smt_scope::{Z3Parser, LogParser};
use smt_scope::analysis::{InstGraph, LogInfo, RedundancyAnalysis, ProblemBehaviours};
use smt_scope::display_with::{DisplayConfiguration, DisplayCtxt, DisplayWithCtxt, SymbolReplacement};
use smt_scope::formatter::TermDisplayContext;

struct Bounded { text: String, truncated: bool }
impl fmt::Write for Bounded {
    fn write_str(&mut self, s: &str) -> fmt::Result {
        let mut end = s.len().min(65536usize.saturating_sub(self.text.len()));
        while !s.is_char_boundary(end) { end -= 1; }
        self.text.push_str(&s[..end]);
        if end < s.len() { self.truncated = true; Err(fmt::Error) } else { Ok(()) }
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = env::args().collect();
    if args.len() < 3 { return Err("Usage: scope-ablation-export TRACE OUTPUT [--skip-loops]".into()); }
    let started = Instant::now();
    let (_, parser) = Z3Parser::from_file(&args[1]).map_err(|e| format!("{e:?}"))?;
    let mut parser = parser.process_all().map_err(|e| format!("{e:?}"))?;
    let parse_s = started.elapsed().as_secs_f64();
    let t = Instant::now();
    let log = LogInfo::new(&parser);
    let redundancy = RedundancyAnalysis::new(&parser);
    let counts_s = t.elapsed().as_secs_f64();
    let t = Instant::now();
    let mut graph = InstGraph::new_lite(&parser).map_err(|e| format!("{e:?}"))?;
    let graph_s = t.elapsed().as_secs_f64();
    let t = Instant::now();
    let behaviours = if args.iter().any(|s| s == "--skip-loops") { None } else {
        let loops = graph.search_matching_loops(&mut parser);
        Some(ProblemBehaviours::find(loops, &redundancy))
    };
    let behaviour_s = t.elapsed().as_secs_f64();
    let t = Instant::now();
    // Same sum used by QuantifierAnalysis::quant_sum_cost, without constructing
    // its dependency maps (which are not needed for this pilot).
    let mut costs = HashMap::new();
    for d in parser.instantiations_data() {
        if let Some(q) = d.match_.kind.quant_idx() {
            *costs.entry(q).or_insert(0.0) += graph.raw[d.iidx].cost;
        }
    }
    let display = TermDisplayContext::s_expression();
    let ctxt = DisplayCtxt { parser: &parser, config: DisplayConfiguration {
        replace_symbols: SymbolReplacement::None,
        ast_depth_limit: nonmax::NonMaxU32::new(64).map(Into::into),
        ..Default::default()
    }, term_display: &display };
    let quantifiers: Vec<Value> = parser.quantifiers().iter_enumerated().map(|(qidx,q)| {
        let count = log.quant_insts(qidx);
        let cost = costs.get(&qidx).copied().unwrap_or(0.0);
        let patterns: Vec<_> = redundancy.per_quant.iter_enumerated()
            .filter(|(p,_)| p.quant == qidx).map(|(p,r)| json!({
                "pattern_id":format!("{:?}",p.pat),
                "unique_instances":r.unique_count(), "redundant_instances":r.redundant_count(),
                "unique_matching_inputs":r.unique_inputs(),
                "multiplicativity":r.input_multiplicativity()
            })).collect();
        let mut formula = Bounded { text:String::new(), truncated:false };
        let _ = write!(&mut formula,"{}",q.term.with(&ctxt));
        json!({"id":format!("{qidx:?}"),
            "qid":q.kind.user_name().map(|n|parser[n].to_string()),
            "quantifier_smt":formula.text, "formula_rendering_byte_truncated":formula.truncated,
            "metrics":{"observed_instantiation_events":count,"total_cost":cost,
                "average_cost":if count>0 {Some(cost/count as f64)} else {None}},
            "multiplicativity_by_pattern":patterns})
    }).collect();
    let problems: Vec<_> = behaviours.iter().flat_map(|b|
        b.errors.iter().chain(b.warnings.iter())).map(|b|json!({
        "kind":b.kind_str(),"detail":b.detail(),"suspicious":b.sus,
        "quantifier_ids":b.quant_pats(&parser,&graph).iter()
            .map(|q|format!("{:?}",q.quant)).collect::<Vec<_>>()
    })).collect();
    let export_s = t.elapsed().as_secs_f64();
    let i = &log.inst;
    let output = json!({
        "scope":"SMT Scope analysis of diagnostic replay trace; not original Verus search",
        "aggregate":{"instantiations":i.insts,"ground_terms_enodes":i.enodes,
            "given_equalities":i.geqs,"given_equalities_nontrivial":i.geqs_nontrivial(),
            "transitive_equalities":i.treqs,"transitive_equalities_with_errors":i.treqs_error,
            "proof_steps":i.proofs,"nontrivial_non_quantifier_proof_steps":i.proofs_nt_nq,
            "cdcl_tree_nodes":i.cdcls,"ematching_quantifier_events":log.match_.quantifiers,
            "mbqi_events":log.match_.mbqi,"theory_solving_events":log.match_.theory_solving,
            "axiom_events":log.match_.axioms,"quantifiers":quantifiers.len()},
        "problem_behaviours":problems,"behaviour_detection_run":behaviours.is_some(),
        "quantifiers":quantifiers,
        "timing_seconds":{"parse":parse_s,"counts_redundancy":counts_s,
            "graph_and_cost":graph_s,"behaviours":behaviour_s,"export":export_s,
            "total_before_write":started.elapsed().as_secs_f64()}});
    fs::write(&args[2],serde_json::to_vec_pretty(&output)?)?;
    Ok(())
}
