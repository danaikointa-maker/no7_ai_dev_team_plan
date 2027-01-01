# Batch 079 — Task board browser regression

2027-01-01 · M0 PARTIAL · baseline `04f47ea`.

Chromium on the synthetic loopback preview passed: a wrong-project task
list fixture triggers an error without rendering the fixture; reloading
after removing the fixture recovers the No7 API list. The existing project
filter, role denial and stale-response checks also passed. This test makes
no database writes. Build and deployment are unchanged; Windows and template
integration were not run. Register remains 1 DONE / 11 WAITING / 2 BLOCKED.