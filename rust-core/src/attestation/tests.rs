use super::*;

#[test]
fn extended_attestation_selftest() {
    let r = selftest().expect("selftest run");
    assert_eq!(r["ok"], true, "{}", r);
    assert_eq!(r["formats"]["tpm"]["verified"], true, "{}", r);
    assert_eq!(r["formats"]["androidKey"]["verified"], true, "{}", r);
    assert_eq!(r["formats"]["apple"]["verified"], true, "{}", r);
    assert_eq!(r["revocation"]["crlGood"], true, "{}", r);
    assert_eq!(r["revocation"]["ocspGood"], true, "{}", r);
    assert_eq!(r["mds"]["matched"], true, "{}", r);
    assert_eq!(r["mds"]["trustedByMetadata"], true, "{}", r);
}
