# Abu Haiba Widget: emulator tests

Test scripts and a test build of the app, run on a GitHub-hosted Android emulator.
The test build is signed with a throwaway key (CN=CI emulator only). It is not the release build.
This repo holds no app source code and no release keys.

Run the workflow "Widget 0.8 emulator tests" by hand. Results go to a `results-<run id>` branch under `out/receipt`.
