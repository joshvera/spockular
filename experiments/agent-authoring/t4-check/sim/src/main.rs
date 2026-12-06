//! Random runs of the Rust Raft election code, logged as a `spock trace` JSON-lines trace.
//! usage: sim SEED STEPS FIELDS   (FIELDS = full | node | thin)
//!   full: node state + network (rvs, vts); node: node state only; thin: role, term, votes, log
use raft_election::{Msg, Node, Role};
use std::collections::BTreeSet;

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
}

fn role(r: Role) -> &'static str {
    match r {
        Role::Follower => "\"Follower\"",
        Role::Candidate => "\"Candidate\"",
        Role::Leader => "\"Leader\"",
    }
}

fn state(nodes: &[Node], sent: &BTreeSet<String>, fields: &str) -> String {
    let map = |f: &dyn Fn(&Node) -> String| {
        let items: Vec<String> = nodes.iter().map(|n| format!("[{},{}]", n.id, f(n))).collect();
        format!("[{}]", items.join(","))
    };
    let mut parts = vec![
        format!("\"role\":{}", map(&|n| role(n.role).to_string())),
        format!("\"term\":{}", map(&|n| n.term.to_string())),
        format!(
            "\"votes\":{}",
            map(&|n| format!("[{}]", n.votes.iter().map(|v| v.to_string()).collect::<Vec<_>>().join(",")))
        ),
        format!(
            "\"log\":{}",
            map(&|n| format!("[{}]", n.log.iter().map(|v| v.to_string()).collect::<Vec<_>>().join(",")))
        ),
    ];
    if fields != "thin" {
        parts.push(format!(
            "\"voted_for\":{}",
            map(&|n| match n.voted_for {
                None => "\"None\"".to_string(),
                Some(v) => format!("{{\"Some\":{v}}}"),
            })
        ));
    }
    if fields == "full" {
        let rvs: Vec<&String> = sent.iter().filter(|s| s.contains("\"lli\"")).collect();
        let vts: Vec<&String> = sent.iter().filter(|s| s.contains("\"granted\"")).collect();
        parts.push(format!("\"rvs\":[{}]", rvs.iter().map(|s| s.as_str()).collect::<Vec<_>>().join(",")));
        parts.push(format!("\"vts\":[{}]", vts.iter().map(|s| s.as_str()).collect::<Vec<_>>().join(",")));
    }
    format!("{{{}}}", parts.join(","))
}

fn encode(m: &Msg) -> String {
    match m {
        Msg::RequestVote { term, from, last_log_term, last_log_index } => format!(
            "{{\"from\":{from},\"lli\":{last_log_index},\"llt\":{last_log_term},\"term\":{term}}}"
        ),
        Msg::Vote { term, from, to, granted } => {
            format!("{{\"from\":{from},\"granted\":{granted},\"term\":{term},\"to\":{to}}}")
        }
    }
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a[1] == "replay" {
        return replay(&a[2], &a[3]);
    }
    let mut rng = Rng(a[1].parse::<u64>().unwrap() * 2654435761 + 1);
    let steps: usize = a[2].parse().unwrap();
    let fields = a[3].as_str();
    let mut nodes: Vec<Node> = (0..3).map(|i| Node::new(i, 3)).collect();
    let mut net: Vec<Msg> = Vec::new(); // every message ever sent
    let mut sent: BTreeSet<String> = BTreeSet::new();
    println!("{{\"action\":null,\"args\":[],\"state\":{}}}", state(&nodes, &sent, fields));
    let mut taken = 0;
    let mut tries = 0;
    while taken < steps && tries < steps * 50 {
        tries += 1;
        let n = rng.below(3);
        let (action, out) = match rng.below(4) {
            // The environment's bounds: timeout only below term 2, append only on an empty log.
            0 if nodes[n].term < 2 && nodes[n].role != Role::Leader => ("timeout", nodes[n].timeout()),
            1 if nodes[n].role == Role::Leader && nodes[n].log.is_empty() => {
                nodes[n].client_append();
                ("client_append", vec![])
            }
            2 | 3 if !net.is_empty() => {
                let m = net[rng.below(net.len())].clone();
                let ok = match &m {
                    Msg::RequestVote { from, .. } => *from as usize != n,
                    Msg::Vote { to, .. } => *to as usize == n,
                };
                if !ok {
                    continue;
                }
                let name = if matches!(m, Msg::RequestVote { .. }) { "recv_rv" } else { "recv_vote" };
                (name, nodes[n].handle(m))
            }
            _ => continue,
        };
        for m in out {
            if sent.insert(encode(&m)) {
                net.push(m);
            }
        }
        taken += 1;
        println!(
            "{{\"action\":\"State::{action}\",\"args\":[{n}],\"state\":{}}}",
            state(&nodes, &sent, fields)
        );
    }
}

/// Replay a case file's inputs on the code, trying every choice of delivered message.
/// Writes one trace per resolution (node fields) to OUTDIR/<k>.jsonl; prints the count.
fn replay(case: &str, outdir: &str) {
    let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(case).unwrap()).unwrap();
    let inputs: Vec<(String, usize)> = v["inputs"]
        .as_array()
        .unwrap()
        .iter()
        // An input the case expects refused is one the environment refuses (the bounds), so
        // the harness never calls the code with it.
        .filter(|i| i["expect"].as_str() != Some("refused"))
        .map(|i| (i["action"].as_str().unwrap().to_string(), i["args"][0].as_u64().unwrap() as usize))
        .collect();
    std::fs::create_dir_all(outdir).unwrap();
    let mut count = 0;
    let nodes: Vec<Node> = (0..3).map(|i| Node::new(i, 3)).collect();
    let first = format!("{{\"action\":null,\"args\":[],\"state\":{}}}", state(&nodes, &BTreeSet::new(), "full"));
    dfs(&inputs, 0, nodes, Vec::new(), BTreeSet::new(), vec![first], outdir, &mut count);
    println!("{count}");
}

#[allow(clippy::too_many_arguments)]
fn dfs(
    inputs: &[(String, usize)],
    i: usize,
    nodes: Vec<Node>,
    net: Vec<Msg>,
    sent: BTreeSet<String>,
    lines: Vec<String>,
    outdir: &str,
    count: &mut usize,
) {
    if *count >= 5000 {
        return;
    }
    if i == inputs.len() {
        std::fs::write(format!("{outdir}/{count}.jsonl"), lines.join("\n") + "\n").unwrap();
        *count += 1;
        return;
    }
    let (action, n) = (&inputs[i].0, inputs[i].1);
    let short = action.trim_start_matches("State::");
    let mut options: Vec<Option<Msg>> = Vec::new();
    match short {
        "timeout" | "client_append" => options.push(None),
        "recv_rv" => options.extend(net.iter().filter(|m| matches!(m, Msg::RequestVote { from, .. } if *from as usize != n)).cloned().map(Some)),
        "recv_vote" => options.extend(net.iter().filter(|m| matches!(m, Msg::Vote { to, .. } if *to as usize == n)).cloned().map(Some)),
        _ => panic!("unknown action {action}"),
    }
    for opt in options {
        let mut nodes2: Vec<Node> = nodes.iter().map(|x| Node { id: x.id, cluster_size: x.cluster_size, role: x.role, term: x.term, voted_for: x.voted_for, votes: x.votes.clone(), log: x.log.clone() }).collect();
        let mut net2 = net.clone();
        let mut sent2 = sent.clone();
        let out = match (short, opt) {
            ("timeout", _) => nodes2[n].timeout(),
            ("client_append", _) => { nodes2[n].client_append(); vec![] }
            (_, Some(m)) => nodes2[n].handle(m),
            _ => unreachable!(),
        };
        for m in out {
            if sent2.insert(encode(&m)) {
                net2.push(m);
            }
        }
        let mut lines2 = lines.clone();
        lines2.push(format!("{{\"action\":\"{action}\",\"args\":[{n}],\"state\":{}}}", state(&nodes2, &sent2, "full")));
        dfs(inputs, i + 1, nodes2, net2, sent2, lines2, outdir, count);
    }
}
