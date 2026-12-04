# Third-party preview media — provenance and attribution

> **Release candidate / publication check.** The DROID source video is described by its publishers as CC BY 4.0. RoboInter's data card additionally directs users to the source terms of RoboInter, DROID and RH20T; it does **not** establish one uniform license for every derivative annotation. Confirm any additional reuse conditions applicable to the RoboInter annotation overlays before making the GIFs public, particularly when using the project to solicit commercial collaboration. This document records credit; it is not a separate grant of rights.

## Preview files

| Preview | Source video | OSCF selected event | Size / frames |
|---|---|---|---|
| `assets/robointer_droid_71062_event_36.gif` | `71062_exterior_image_2_left.mp4` | `RELATION_INCONSISTENT`, around source frame 36 | 480×270, 14 frames |
| `assets/robointer_droid_71062_event_205.gif` | `71062_exterior_image_2_left.mp4` | `RELATION_INCONSISTENT`, around source frame 205 | 480×270, 19 frames |

These two clips are **different temporal windows from the same episode**, not two independent sample videos. They are short, downsampled GIF visualizations made by OSCF from the original frames with annotation bounding boxes, labels, and candidate captions. GIF frame sampling, palette reduction, compression and overlays alter the original footage. They are not ground truth, independent verification of a recording defect, or evidence that a task failed. Do not interpret an apparent box issue without checking the original video and annotations.

## Source and credit

- Original robotics video provenance: **DROID Dataset Team**, *DROID: A Large-Scale In-the-Wild Robot Manipulation Dataset*, RSS 2024. Official project: https://droid-dataset.github.io/ . The published full DROID dataset is described as **CC BY 4.0**: https://creativecommons.org/licenses/by/4.0/ .
- Intermediate annotations and demo: **RoboInter project / InternRobotics**, *RoboInter: A Holistic Intermediate Representation Suite Towards Robotic Manipulation*, 2026. Dataset https://huggingface.co/datasets/InternRobotics/RoboInter-Data and demo https://github.com/InternRobotics/RoboInter/tree/main/RoboInterData-Demo . The source Demo episode key is `71062_exterior_image_2_left`.
- Changes: **OSCF Capture Guardian** generated selected short GIF windows, overlaid `GRIPPER` / `OBJECT` annotations and automated `REVIEW CANDIDATE` banners, reduced resolution, resampled frames and quantized colors. This is a derivative visualization, not original footage created by OSCF.
- The repository's MIT license covers OSCF code where applicable; **third-party preview media retains applicable upstream media/annotation terms**, not the software's MIT license.

The previews do **not** come from RH20T `scene_0010`. Avoid substituting RH20T-NC footage into promotional collaboration posts without separate rights review. Official RH20T licensing: https://rh20t.github.io/ .

## Final publishing check

- [ ] Verify that the original `71062_exterior_image_2_left` MP4 is indeed part of the DROID-derived subset and review all RoboInter annotation reuse requirements.
- [ ] Keep the DROID/RoboInter credits, license link, description of modifications and source episode key with any copied GIF (README, forum attachment, or social post).
- [ ] Confirm no identifiable people, private labels, or unrelated sensitive information appear in the two excerpts.
- [ ] Keep the language *review candidate*, not *confirmed annotation error*, *failed grasp*, or *zero false positives*.
- [ ] Obtain rights holder clarification if RoboInter annotation-overlay reuse remains ambiguous.
