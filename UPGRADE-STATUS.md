# KrishiAI 2.2 — partial integration

This branch is a staging branch, not the full KrishiAI 2.2 application. Do not merge or deploy it as a release. It includes the satellite NDVI service, disease inference module and model downloader, independent ledger calculations, corresponding core tests and repository hygiene updates from the 2.2 release.

The remaining application source, API integration, database migrations, frontend, dependency and Docker configurations, and retrained crop model still need to be imported from the complete release archive. The existing default branch is not modified. Live provider and model integration have not been verified.

A previously tracked environment file has been removed from this branch's snapshot only; rotate any exposed credentials. Removing a file from a new commit does not erase its history.
