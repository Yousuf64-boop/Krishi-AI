# KrishiAI 2.6

[Setup and demo](README.md#upgrading-an-existing-installation) · [Monitoring](MONITORING.md) · [Presentation guide](PRESENTATION.md)

Run `py -3.12 demo.py --setup` to install the PDF renderer and refresh local dependencies. Preserve your private `.env`. Add `GEMINI_API_KEY` for streaming chat. English, Bengali and Hindi voice features depend on browser support. Keyless Sentinel-2 history works independently of Copernicus OAuth. The API connections page checks service availability.

The regional model now supports two-crop comparisons, estimated SHAP contributions and one-click field analysis. PDF reports use previously saved snapshots and require a new analysis for older rankings. The latest revision uses 300 trees plus KNN with either district coordinates or historical crop leaders. The regional CSV remains unchanged. Restart the launcher after updating. Earlier reports remain available under their original model version.

# KrishiAI 2.5

The [regional crop model](REGIONAL-DATA.md) is now the default dashboard mode. Existing NPK endpoints remain available. No migration or additional dependency is required for this upgrade.

# KrishiAI 2.4

See [PRESENTATION.md](PRESENTATION.md) for setup, results, sources and limitations. COMPARISON.md describes the previous 2.3 release. Keep local credentials out of Git and rotate any credentials previously exposed in history.
