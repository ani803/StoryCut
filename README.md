# Storycut • Windows quick start

Build a first cut from local video files and import it into DaVinci Resolve Free. This is a local Python app with a browser interface. No Auto-Editor, cloud key or Studio license is needed for the standard export.

## First run

1. Extract the whole ZIP into a writable folder, for example Documents/Storycut. Use 64-bit Python 3.12 for Windows with Tcl/Tk, pip and the Python launcher enabled. Get Python from https://www.python.org/downloads/windows/ if needed.
2. Double-click Start.cmd. It creates a private .venv and downloads PyAV, NumPy and Pillow from your configured Python package index. Keep the terminal open. If no browser opens, copy its local URL into Edge or Chrome.
3. Choose videos. Hold Ctrl to select several from the same folder. Choosing again replaces the set. Start with a few short, constant-frame-rate MP4 or MOV files. The order returned by the file picker determines source order.
4. Try 20 seconds, Vintage, and “Old friends on our last walk around campus.” Select Analyse & build cuts. A cached scan is reused until you reselect footage. Reselect if you replace files. The default uses visual features and keyword templates. For scene-specific writing, enable local AI below.
5. Compare the three story structures. Scroll sideways for more shots. Use the arrows to reorder or × to remove. Reset restores the current shot list. Edit each suggested voiceover directly. Use a line break per subtitle. Changes to the brief require a new analysis, which resets manual edits. Export before closing or reloading.
6. Export for Resolve and choose a parent directory. Each export creates a new timestamped folder. Keep your originals in place.

## Bring the edit into Resolve

Open a project, preferably a new 30 fps project for your first test. Use File → Import → Timeline and choose Rough cut.fcpxml. Allow source media import. If clips appear offline, relink to the original folder. Check the first and last frame of each clip and sync before finishing.

Alternatively, with your intended project open, read the single command in Import into Resolve.txt and paste it into Workspace → Console → Lua. It asks Resolve to import the exported timeline and select it. This optional command depends on your build's scripting permissions. Use the menu if it fails. Use one method per export to avoid duplicates.

Import Voiceover.srt separately into the Media Pool and drag it onto a subtitle track at the timeline start. It is a proposed narration with approximate timings based on word count. It contains no recorded voice or transcript. Clear the script before export to omit it. Direction.txt contains the selected script and styling advice. Shot list.csv lists source frame numbers, edit lengths and suggestions. Analysis.json contains shot measurements, script options and selected cuts. Exports include local file paths.

## Optional local AI director

Close the previous Storycut terminal and launch Start.cmd from this new extracted folder. Open Ollama for Windows. Storycut lists compatible local vision models at startup. Auto-detect prefers gemma4:12b, then loaded vision models, then other installed vision models alphabetically. It checks again on analysis. Selecting a model in Ollama Chat does not set the Storycut dropdown. No model is downloaded by Storycut.

Click Refresh after installing a model. Test vision sends a generated solid red sample to the selected model and checks the response. A pass turns on Local AI director. You can also tick the checkbox directly. The selected model handles both analysis and writing. Large models can run slowly on limited GPU memory.

If missing, run ollama list in PowerShell. If gemma4:12b is absent, run ollama pull gemma4:12b. Update Ollama if the model is installed but lacks vision capabilities in the listing. Known cloud models and text-only models are excluded. If Ollama is offline, uncheck Local AI director and re-run for template mode.

Enable Local AI director before analysis. Storycut sends representative JPEGs, your brief and shot descriptions to the local Ollama endpoint at 127.0.0.1 port 11434. It uses one model call per candidate plus three for writing. Try short clips first. Close other GPU-heavy apps if memory is tight. Without a working model you get a warning and fallback templates. There is no remote inference endpoint in Storycut. Verify all generated descriptions and scripts.

## What shapes the cut

- Cinematic builds from slower shots toward motion and then settles. Film favours longer takes. Vintage favours shorter, brighter fragments. Colour grades and transitions are suggestions only.
- The engine decodes video and samples approximately every 0.4 seconds. It looks for abrupt colour changes, measures brightness, edge detail and movement, and divides long scenes into candidate windows. It scores brief keywords in filenames and labels. Local AI adds relevance scores from representative frames. The order options favour rising energy, immediate movement or source order. A single shot can limit differences between options.
- The timeline is 1920 × 1080 at 30 fps. Durations are capped at the target without looping source frames. Shortages and rounding may shorten the result. Audio follows the source clips when available. Speech, musical beats and continuity of dialogue are not analysed. Use this for visual montages and B-roll. Verify phone rotation, variable frame rate, HDR, unusual codecs, audio channels and source timecode in Resolve. Convert problem sources to constant frame rate and rescan. There is no rendered video preview in the app.
- Closing the terminal stops the server and clears the in-memory project. Avoid sharing its private local URL. The app does not overwrite footage or edit your active timeline in place.

## Troubleshooting and tests

If setup fails, use a clean extracted folder with Python 3.12 installed. Open PowerShell there and run the following commands individually.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe app.py

Run the included synthetic media tests from that folder with

    .\.venv\Scripts\python.exe -m unittest -v

The tests check source bounds, non-overlap, frame timing, chronological ordering, XML parsing, timecode and simulated model responses. They do not launch Resolve or a real AI model.
