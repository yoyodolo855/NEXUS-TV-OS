use super::*;

fn diag_console(tree: &str) -> Vec<u8> {
    format!(
        "[    0.000000][    T0] Linux version 6.1.172-nexus-diagnostic (nexus@diagnostic)\n\
         [    2.6][    T1] NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC\n\
         NEXUS_DIAG: PID=1 machine=aarch64 release=6.1.172-nexus-diagnostic\n\
         [    2.6][    T1] NEXUS_DIAG: PID=1 machine=aarch64 release=6.1.172-nexus-diagnostic\n\
         NEXUS_DIAG: IDLE\n\
         [    2.6][    T1] NEXUS_DIAG_PROOF_BEGIN\n\
         [    2.6][    T1] NEXUS_DIAG_TREE present={tree}\n\
         [    2.6][    T1] NEXUS_DIAG_PROOF_END\n"
    )
    .into_bytes()
}

#[test]
fn a_complete_diagnostic_run_is_reported() {
    let report = Report::classify(&diag_console("second"), None);
    assert_eq!(report.verdict, Verdict::DiagnosticRan);
    assert_eq!(report.verdict.code(), 0);
    assert!(report.init_pid1 && report.init_idle);
    assert!(report.early_marker && report.proof_block);
    assert_eq!(report.tree, Some(Tree::Second));
    assert!(!report.panic);
}

#[test]
fn the_banner_alone_is_not_a_run() {
    let console = b"[ 0.0] Linux version 6.1.172-nexus-diagnostic (x)\n";
    let report = Report::classify(console, None);
    assert!(report.diagnostic_banner);
    assert!(!report.init_pid1);
    assert_eq!(report.verdict, Verdict::Undetermined);
}

#[test]
fn an_empty_capture_is_undetermined_not_stock() {
    let report = Report::classify(b"", None);
    assert_eq!(report.verdict, Verdict::Undetermined);
    assert_eq!(report.verdict.code(), 3);
}

#[test]
fn a_stock_banner_without_any_marker_is_stock() {
    let console = b"[ 0.0] Linux version 4.19.172 (foxluo@hugsun02) #87 SMP\n";
    let report = Report::classify(console, None);
    assert_eq!(report.verdict, Verdict::StockRan);
    assert_eq!(report.verdict.code(), 1);
}

#[test]
fn a_stock_banner_beside_our_marker_is_not_stock() {
    // Both banners can appear if the capture spans two boots; that is not a
    // clean stock result.
    let mut console = b"[ 0.0] Linux version 4.19.172 (x)\n".to_vec();
    console.extend_from_slice(&diag_console("head"));
    let report = Report::classify(&console, None);
    assert_eq!(report.verdict, Verdict::DiagnosticRan);
}

#[test]
fn every_tree_state_parses() {
    for (raw, expected) in [
        ("head", Tree::Head),
        ("second", Tree::Second),
        ("absent", Tree::Absent),
        ("unreadable", Tree::Unreadable),
        ("something-else", Tree::Other("something-else".into())),
    ] {
        let report = Report::classify(&diag_console(raw), None);
        assert_eq!(report.tree, Some(expected), "for {raw}");
    }
}

#[test]
fn a_tree_line_property_is_taken_verbatim() {
    // The line ends with a newline; the value must not absorb it.
    assert_eq!(
        Tree::parse("NEXUS_DIAG_TREE present=head\nnext"),
        Some(Tree::Head)
    );
    assert_eq!(Tree::parse("no tree line here"), None);
}

#[test]
fn the_proof_block_needs_both_ends() {
    let only_begin = "Linux version 6.1.172-nexus-diagnostic\nNEXUS_DIAG: PID=1 machine=aarch64\n\
                      NEXUS_DIAG_PROOF_BEGIN\n";
    let report = Report::classify(only_begin.as_bytes(), None);
    assert!(!report.proof_block);
    let mut complete = only_begin.to_string();
    complete.push_str("NEXUS_DIAG_PROOF_END\n");
    assert!(Report::classify(complete.as_bytes(), None).proof_block);
}

#[test]
fn panics_are_classified_by_whether_the_init_announced_one() {
    let mut announced = diag_console("head");
    announced.extend_from_slice(
        b"[ 63.4] NEXUS_DIAG_TRIGGERING_PANIC\n[ 63.4] Kernel panic - not syncing\n",
    );
    let report = Report::classify(&announced, None);
    assert!(report.panic && report.panic_announced);
    assert!(report.detail().iter().any(|line| line.contains("expected")));

    let mut surprise = diag_console("head");
    surprise.extend_from_slice(b"[ 1.0] Kernel panic - not syncing\n");
    let report = Report::classify(&surprise, None);
    assert!(report.panic && !report.panic_announced);
    assert!(report
        .detail()
        .iter()
        .any(|line| line.contains("unexpected")));
}

#[test]
fn the_pmsg_marker_is_reported_only_when_present() {
    let console = diag_console("head");
    assert!(!Report::classify(&console, None).pmsg_marker);
    assert!(!Report::classify(&console, Some(b"nothing")).pmsg_marker);
    let report = Report::classify(&console, Some(b"NEXUS_DIAG_PMSG_MARKER_6_1\n"));
    assert!(report.pmsg_marker);
    assert_eq!(report.pmsg_bytes, 27);
}

#[test]
fn json_carries_every_field() {
    let report = Report::classify(
        &diag_console("second"),
        Some(b"NEXUS_DIAG_PMSG_MARKER_6_1\n"),
    );
    let json = report.json();
    for key in [
        "\"verdict\":\"DIAGNOSTIC_RAN\"",
        "\"tree\":\"second\"",
        "\"pmsg_marker\":true",
        "\"init_idle\":true",
    ] {
        assert!(json.contains(key), "missing {key} in {json}");
    }
    // No tree line at all must serialise as null, not an empty string.
    let bare = Report::classify(
        b"Linux version 6.1.172-nexus-diagnostic\nNEXUS_DIAG: PID=1 machine=x\n",
        None,
    );
    assert!(bare.json().contains("\"tree\":null"));
}

#[test]
fn arguments_are_parsed_strictly() {
    let args = parse_args(
        [
            "--console".into(),
            "c".into(),
            "--pmsg".into(),
            "p".into(),
            "--json".into(),
        ]
        .into_iter(),
    )
    .expect("valid");
    assert_eq!(args.console, PathBuf::from("c"));
    assert_eq!(args.pmsg, Some(PathBuf::from("p")));
    assert!(args.json);

    for bad in [
        vec!["--pmsg".to_string()],
        vec!["--console".to_string()],
        vec!["--console".into(), "c".into(), "--unknown".into()],
        vec![],
    ] {
        assert!(
            parse_args(bad.clone().into_iter()).is_err(),
            "accepted {bad:?}"
        );
    }
}
