# Storycut • Windows quick start

Build a first cut from local video files and import it into DaVinci Resolve Free. This is a local Python app with a browser interface. No Auto-Editor, cloud key or Studio license is needed for the standard export.

## First run

1. Extract the whole ZIP into a writable folder, for example Documents/Storycut. Use 64-bit Python 3.12 for Windows with Tcl/Tk, pip and the Python launcher enabled. Get Python from https://www.python.org/downloads/windows/ if needed.
2. Double-click Start.cmd. It creates a private .venv and downloads PyAV, NumPy and Pillow from your configured Python package index. Keep the terminal open. If no browser opens, copy its local URL into Edge or Chrome.
3. Select **Choose videos**. Hold Ctrl to select several files. **Add videos** appends clips from other folders, skipping duplicate paths. Use × on a thumbnail to remove a clip from the project. Start with a few short, constant-frame-rate MP4 or MOV files. The file picker determines source order.
4. Choose a target duration or enter a custom length in whole seconds. Try 15s, Vintage, and “Old friends on our last walk around campus.” Select **Build 3 cuts** or press **Ctrl + Enter**. The default uses visual features and keyword templates. For scene-specific writing, enable local AI below.
5. Switch between the three story structures. Scroll sideways for more shots. Drag shots or use the arrows to reorder. Use × to remove a shot, **Undo** to reverse the last shot edit, or **Reset shots** to restore the original order. Each structure keeps its own edits and voiceover. Use one line per subtitle.
6. Export for Resolve and choose a parent directory. Each export creates a new timestamped folder. Keep your originals in place.

### Editing and recovery

Changing settings leaves the current timeline available for export. **Rebuild 3 cuts** applies your changes and replaces the previous edits on success. Cancel waits for the current scan step or Ollama request to finish. A cancelled or failed rebuild leaves the previous cut available. Adding or removing source files clears all three cuts.

Storycut remembers the settings, chosen structure, shot order and narration when you reload the same tab with browser session storage available. The server holds one project in memory. Use one tab per session and export before closing. Keep the **static** folder beside **app.py** when moving the app.

## Bring the edit into Resolve

Open a project, preferably a new 30 fps project for your first test. Use File → Import → Timeline and choose Rough cut.fcpxml. Allow source media import. If clips appear offline, relink to the original folder. Check the first and last frame of each clip and sync before finishing.

Alternatively, with your intended project open, read the single command in Import into Resolve.txt and paste it into Workspace → Console → Lua. It asks Resolve to import the exported timeline and select it. This optional command depends on your build's scripting permissions. Use the menu if it fails. Use one method per export to avoid duplicates.

Import Voiceover.srt separately into the Media Pool and drag it onto a subtitle track at the timeline start. It is a proposed narration with approximate timings based on word count. It contains no recorded voice or transcript. Clear the script before export to omit it. Direction.txt contains the selected script and styling advice. Shot list.csv lists source frame numbers, edit lengths and suggestions. Analysis.json contains shot measurements, script options and selected cuts. Exports include local file paths.

## Optional local AI director

Close the previous Storycut terminal and launch Start.cmd from this new extracted folder. Open Ollama for Windows. Storycut lists compatible local vision models at startup. Auto-detect prefers gemma4:12b, then loaded vision models, then other installed vision models alphabetically. It checks again on analysis. Selecting a model in Ollama Chat does not set the Storycut dropdown. No model is downloaded by Storycut.

Click the Ollama status in the header or the gear next to the model to open **Local models**. Click **Refresh** after installing a model. **Test vision** checks the selected model with a generated red image and leaves the AI switch unchanged. Turn on **Local AI director** to use auto-detection. Selecting a model explicitly also switches AI on. The selected model handles both analysis and writing. Large models can run slowly on limited GPU memory.

If missing, run `ollama list` in PowerShell. To install the preferred model yourself, run `ollama pull gemma4:12b`. Update Ollama if an installed vision model lacks vision capabilities in the listing. Known cloud models and text-only models are excluded. Discovery runs in the background. You can import and build with AI off immediately.

With AI on, Storycut sends representative JPEGs, your brief and shot descriptions to the local Ollama endpoint at 127.0.0.1 port 11434. It uses one call per uncached candidate plus three for writing. It reuses scans for files with unchanged size and modification time. Changing only duration also reuses recent vision scores for the same images, model, style and brief. Try short clips first. Close other GPU-heavy apps if memory is tight.

If Ollama or vision analysis fails, the timeline shows a warning and uses visual analysis and template scripts. If an individual script fails, its voiceover is marked **Template**. Verify generated descriptions and narration against your footage.

## Optional sequence ideas from ChatGPT or Claude

Build a cut, select a structure with at least two shots, then click **Sequence ideas** next to Export. Refine the sequencing brief without changing your project settings. For example, try “Start with the celebration, flash back to the preparations and end on a quiet detail.”

- **Use a chat** works without an API key. Review the prompt, copy it into ChatGPT or Claude, and paste the JSON response into **Chat reply**. Click **Preview ideas**. You can also paste a single order such as `3, 1, 2` for three shots.
- **Use an API key** sends the prompt directly to the selected provider when you click **Send prompt**. Set the Windows environment variable `OPENAI_API_KEY` for OpenAI or `ANTHROPIC_API_KEY` for Claude and restart Storycut. Keys are read by the local Python server. Keep them out of the brief and project files. API charges may apply. Storycut uses [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) and [Claude structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).

The preview shows up to three alternatives. Each must include the current shots exactly once. For more than 48 shots, Storycut groups neighbouring shots into numbered beats and shows a representative thumbnail for each. Shots within a beat stay together. **Apply order** changes just the selected timeline. **Undo** restores the previous order. Check the voiceover again before export.

Cloud sequencing is optional. Normal builds and Ollama analysis stay local. The prompt includes your sequencing brief, style, structure, numbered shot descriptions and durations. With Ollama enabled, descriptions may contain sensitive scene details. Review the prompt before sharing. Storycut excludes video files, frames, paths, filenames and voiceover fields.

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

The tests cover source selection, scan reuse, source bounds, non-overlap, timing, XML, reordered exports, cancellation, model selection and simulated model failures. They do not launch Resolve or a real AI model.
