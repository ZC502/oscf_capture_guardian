# OSCF Capture Guardian

**End-of-Episode Quality Review for Robot Manipulation Data**  
*Catch annotation and gripper–object interaction review candidates before an episode moves further down the data pipeline.*

Robot demonstration collection does not end when the camera stops recording. Missing or unstable annotations, occlusions, and inconsistent gripper–object observations can require time-consuming downstream review and rework. **What if the operator could inspect the suspicious moments immediately after each episode—while the task is still easy to repeat?**

OSCF Capture Guardian is an experimental, **local-first, training-free** post-recording audit and review tool. It reads an episode MP4 and frame-level gripper/object annotations, locates candidate issues, and lets a human decide whether to keep, inspect, or suggest recapture. It does **not** claim that a flagged episode is physically invalid, nor does it automatically discard data.

![Real RoboInter DROID-derived annotation review candidate near frame 36](assets/robointer_droid_71062_event_36.gif)

*Real RoboInter Demo review candidate from the DROID-sourced episode `71062_exterior_image_2_left`. OSCF flagged a possible annotation / gripper–object temporal inconsistency; **this is not an independently verified data error**. This compressed GIF is for navigation only.  For detailed verification, refer to the original [ MP4 and LMDB annotations](https://huggingface.co/datasets/InternRobotics/RoboInter-Data/tree/main/Annotation_demo_app) from the [official RoboInter dataset](https://github.com/InternRobotics/RoboInter/tree/main/RoboInterData-Demo). Source video: DROID Dataset Team (CC BY 4.0). Annotations: RoboInter. Preview overlays and compression: OSCF Capture Guardian.*


[See a second review candidate from the same recorded episode](assets/robointer_droid_71062_event_205.gif) (near frame 205). **No source MP4 or LMDB is redistributed in this repository.**

## Quick start — no RoboInter download required

Python 3.10+; no GPU, pretrained weights, account, or cloud service required.

```powershell
python -m pip install -r requirements.txt
python oscf_capture_guardian.py --demo --serve --out demo/run
```

Open **http://127.0.0.1:8766**. On Windows you can instead double-click `start_demo_windows.bat`.

The built-in demo generates two **synthetic** episodes with identical visual motion: one with consistent annotations (`OK` under the demo rules), and another with an injected object-box displacement and annotation gap (`REVIEW`). The same local reviewer supports event navigation, annotated playback, human decisions, and compact GIF export.

## What the current prototype does

| Input or capability | Current status |
|---|---|
| Source episode MP4 + timestamp/frame index | Supported |
| RoboInter-style `gripper_box` / `object_box` annotations | Supported via the RoboInter Demo LMDB adapter |
| Missing boxes and abrupt 2-D observation changes | Review candidates |
| Gripper–object relative-motion inconsistency | Experimental review candidate |
| Browser playback with decoded-frame fallback | Supported, including sequential frame playback |
| Event navigation, human review, local persistence | Supported |
| Short GIF preview | Supported; Pillow only, no FFmpeg executable |
| Native LeRobot episodes, Isaac Lab HDF5, MuJoCo state logs, ROS bags | **Not yet supported—collaboration welcome** |

**Outputs:** `OK` means *no configured detector fired*; `REVIEW` means *inspect these moments*. A `RECAPTURE SUGGESTED` status requires an explicit human selection. None of these labels certify dataset quality. Original video and annotations are never automatically deleted or uploaded.

### Local reviewer

Select a candidate to jump to the exact frame; compare **GRIPPER** (amber) and **OBJECT** (cyan) overlays with the video; then record an assessment. If your browser cannot decode the MP4 codec, use **sequential frame playback** or single-frame stepping. Review decisions are saved in the run directory (`human_reviews.json`).

A compact GIF can help share a *review candidate*—it is not ground-truth evidence. Use the original MP4 plus source annotations to verify what actually happened.

## Run it with RoboInter Demo data

RoboInter provides example robot manipulation videos and per-frame annotations. See the [RoboInter data card](https://huggingface.co/datasets/InternRobotics/RoboInter-Data) and [official Demo visualizer](https://github.com/Sage-PhysicalAI/RoboInter/tree/main/RoboInterData-Demo).

Expected local layout:

```text
F:\robointer\Annotation_demo_app\
  demo_data\data.mdb
  demo_data\lock.mdb
  videos\<video_name>.mp4
```

Install the optional LMDB reader and discover the available video keys:

```powershell
python -m pip install -r requirements-robointer.txt
python oscf_capture_guardian.py --dataset "F:\robointer\Annotation_demo_app" --list
```

Then audit one episode (replace the example with a key returned by `--list`):

```powershell
python oscf_capture_guardian.py `
  --dataset "F:\robointer\Annotation_demo_app" `
  --video-name "11947_exterior_image_1_left" `
  --out "runs\robointer_11947" --serve
```

Open **http://127.0.0.1:8766**, or use `start_robointer_windows.bat`. The tool runs locally and reads the requested LMDB episode, not the entire dataset.

**Before interpreting any warning, check box alignment.** RoboInter's source annotation coordinate conventions differ between RH20T and other samples. The default `--scale auto` adapts non-RH20T coordinates using the actual MP4 size and leaves RH20T unscaled. If the overlays do not match the video, compare against the official visualizer and try `--scale none`, `--scale official`, or an explicit scale. *A coordinate-scale mismatch is not a physical anomaly.*

**Security:** RoboInter Demo LMDB values are Python-pickled objects. Deserializing untrusted pickles can execute code. Only open data from a source you trust; do not point this tool at arbitrary third-party LMDB files.

### Real RoboInter evaluation and media permissions

The adapter has been exercised on **19 locally downloaded RoboInter Demo videos** on Windows. Reviewers identified candidates such as unstable object-box sizes and missing annotations, alongside normal changes of manipulation target. This is **preliminary, manually inspected evidence—not a benchmark**: the dataset has not been exhaustively labeled for errors or misses, and no zero-false-positive or recapture-efficiency claim is made.

**Media provenance:** This release candidate includes only two short **derived preview GIFs** from the DROID-sourced RoboInter Demo episode `71062_exterior_image_2_left`; it does **not** redistribute the source MP4, LMDB, or any RH20T-NC `scene_0006`–`scene_0010` material. DROID's original dataset is CC BY 4.0; RoboInter instructs users to check its own and underlying dataset terms separately. See [THIRD_PARTY_MEDIA.md](THIRD_PARTY_MEDIA.md) for source URLs, credits, modification notice, and the remaining check on RoboInter annotation-overlay reuse **before public posting**. This repository's software license does not override third-party media terms.

## What to test / how to collaborate

I am looking for collaborators who build **robot demonstration capture tools, data collection workflows, grippers/dexterous hands, or dataset QA systems**. The next high-value step is to test the tool on data from a real capture pipeline and decide where post-episode feedback should be surfaced.

Useful contributions include:

- A small **authorized** episode plus a description of annotation/capture failures (or just a sanitized event trace).
- Feedback about whether the warning means **keep**, **relabel**, **inspect**, or **recapture** in your workflow.
- Help building adapters for **LeRobot**, **Isaac Lab demonstration HDF5**, **MuJoCo recordings**, or **ROS/Gazebo data**, with appropriate timestamp and coordinate conventions.

Please open a GitHub Issue or Discussion **after the repository is published**, or share a reproducible setup. Do not post private capture footage or sensitive recordings publicly.

## Development check

```powershell
python -m unittest discover -s tests -v
python oscf_capture_guardian.py --demo --out demo\run
```

The smoke test uses **synthetic** data. For real data, confirm that frames decode, annotations align, the reviewer can navigate and save judgments, and normal episodes do not produce an unusable volume of alerts. A local reviewer is not a validated robot quality gate.

## Research notes and limitations

OSCF is an **experimental visual annotation and temporal relation auditor**, not a robot controller, a sensor synchronizer, a grasp-success verifier, or a 3-D dynamics/causality engine. The current RoboInter Demo provides a single annotated `object_box` slot, not a guaranteed persistent ID for every object. A change in the annotated object may be a normal task transition; a gap may be occlusion or an object leaving view. Two-dimensional box overlap is not proof of physical contact.

The project also implements **standard Cayley–Dickson octonion multiplication and associator features**. The mapping from video measurements to octonions is exploratory: the associator alone does not establish physical causality, and octonion-derived scores are **not used to make the current automatic `OK`/`REVIEW` decision**. Their incremental benefit over conventional motion and relational features remains to be benchmarked.

For readers interested in the underlying mathematics: John C. Baez, [*The Octonions* (2002)](https://doi.org/10.1090/S0273-0979-01-00934-X). This is a mathematical reference, not validation of OSCF's application. All current detector thresholds are experimental and were not calibrated to a representative robot-capture dataset.

**Release status:** research / collaborator preview. No native LeRobot, Isaac Lab, MuJoCo, or ROS/Gazebo adapter is included yet. No statistical false-positive rate, false-negative rate, physical causal correctness, or production-grade reliability is claimed.
