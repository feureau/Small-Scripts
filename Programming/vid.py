r"""
===============================================================================
vid.py - Advanced Video Encoding and Audio Processing Utility
===============================================================================

DOCUMENTATION & MAINTENANCE POLICY
----------------------------------
This documentation block is a living document integrated directly into the
script source. It MUST be updated with every feature addition, bug fix, or
UI change to ensure that the source code remains the single source of truth
for the tool's capabilities and logic.

Overview
--------
`vid.py` is a professional-grade, GUI-driven batch video processing utility
built on FFmpeg. It focuses on high-quality production pipelines for content
creators, featuring hardware-accelerated NVIDIA NVENC encoding, advanced
audio mastering, and professional subtitle styling.

System Requirements & Dependencies
----------------------------------
*   **Hardware**: NVIDIA GPU (for CUDA/NVENC acceleration).
*   **Tools**: FFmpeg (with `cuda`, `nvenc`, `libass`, `loudnorm`, `dynaudnorm` support).
*   **PyAV**: Required for FFmpeg Dolby Vision RPU injection to preserve frame timestamps.
*   **Optional**: NVEncC (for NVEncC backend; uses FFmpeg preprocessing for unsupported filters).
*   **Library**: `tkinterdnd2` (for drag-and-drop support).
*   **Env Variables**: `FFMPEG_PATH` and `FFPROBE_PATH` (optional).

Core Feature Sets
-----------------

1. **Video Processing (Hardware & Software Accelerated)**:
    *   **Encoders**: H.264, HEVC (H.265), and AV1. Hardware via NVIDIA NVENC, or
        CPU software via libx264 / libx265 / libsvtav1 (selectable Encoder Engine).
    *   **Chroma Subsampling**: 4:2:0 (default, hardware-safe), 4:2:2, 4:4:4
        (CPU software only — H.264/HEVC on libx264/libx265).
    *   **Color Spaces**: Full SDR (BT.709/BT.601/sRGB/BT.2020-SDR) and HDR
        (BT.2020 PQ / BT.2020 HLG) with proper range tagging and optional HDR10
        mastering metadata (ST 2086 + MaxCLL/MaxFALL).
    *   **Scaling**: Smart upscaling (Nearest, Bilinear, Bicubic, Lanczos) with aspect
        ratio handling (Crop/Fill, Pad/Fit, Stretch). NVVFX SuperRes / NGX VSR
        jobs can chain two AI passes for ratios beyond ~2x (e.g. 1080p → 8K),
        with a "Multi-stage SuperRes (>2x)" toggle beside the Upscale Algo
        dropdown in Format & Quality. When chaining, the intermediate and final
        hops can each use their own algorithm and AI level. NVVFX SuperRes
        exposes both of its parameters — superres-mode (Quality-priority /
        Performance-priority) and superres-strength (0.0-1.0) — at the main
        control and per hop.
    *   **Sharpening**: Integrated CAS (Contrast Adaptive Sharpen) and
        matrix-based `unsharp` filters. Enabled by default for all jobs.
    *   **Frame timing**: Every video output uses CFR. The primary source sets
        the exact rate unless FRUC supplies a target. Verification checks the
        finished file's presentation timestamps.
    *   **Motion**: FRUC (Frame Rate Up-Conversion) via `minterpolate`.
    *   **Hybrid (Stacked) Mode**: Specialized layout for vertical from horizontal.
    *   **Hybrid Duo Source Swap**: Exchange Video 1 and Video 2 between fixed
        top/bottom or left/right positions. Position settings and sizes stay
        fixed, including Original/Adaptive aspects; audio stays with Video 1.
    *   **YouTube Compliance**: faststart moov, no edit lists, auto deinterlace.

2. **Audio Mastering & "Loudness War" Tools**:
    *   **Compression / Limiting / Normalization**: acompressor, alimiter,
        dynaudnorm, EBU R128 loudnorm.
    *   **Per-Track Loudness Scope (v8.25)**: choose which output track families
        receive the loudness chain (Mono / Stereo / 5.1 / Eclipsa).
    *   **Measurement**: Post-processing JSON reports with YouTube target comparison.
    *   **Binaural Mixing**: HRTF-based "Sofalizer" for immersive headphone audio.
    *   **Delivery Targets (v8.24)**: Intent-based audio routing with
        auto-adaptation to source channel count.

3. **Subtitle Styling & Burning**:
    *   **Sources**: External `.srt` or embedded streams.
    *   **Styling**: libass with custom fonts, colors, alpha, outlines, shadows.
    *   **Smart Alignment**: Content-relative or Hybrid "Seam".

Workflow Logic
--------------
*   **Job Hashing**: MD5 of processing options for dedup + unique naming.
*   **Threaded Processing**: FFmpeg runs in background threads.
*   **Graceful Exit**: SIGINT/SIGTERM kills FFmpeg and purges temps.

-------------------------------------------------------------------------------
Version History
-------------------------------------------------------------------------------
v8.74 - Mandatory constant frame timing (2026-11-24)
    • Preserve rational source rates across encoders, chapters and layouts.
    • Normalize variable-rate video and verify the timestamps after final muxing.
v8.73 - Hybrid Duo source swapping (2026-11-18)
    • FEATURE: Added a preset/job-level "Swap video sources" checkbox for
      Hybrid Duo, with stable Video 1/Video 2 file controls and a routing
      indicator for stacked, side-by-side, and automatic layouts.
    • PIPELINE: Swap video feeds before positional crop/pad/zoom processing,
      retaining the original pair's layout metadata through multi-stage
      upscaling. Audio, pairing, titles, subtitles, and seam geometry retain
      their existing identities and positions.
    • COMPAT: Missing hybrid_swap_sources defaults to false. Only enabled
      Hybrid Duo swaps add a hash marker; existing output hashes stay intact.
v8.72 - Adaptive aspect ratio for hybrid blocks (2026-11-XX)
    • FEATURE: Added "Adaptive" to the per-block aspect ratio pickers
      for Hybrid (stacked) and Hybrid-Duo (dual source) modes. When the
      canvas aspect is fixed, an adaptive block takes whatever space
      remains after fixed blocks resolve their natural size, so the
      composite matches the requested canvas aspect ratio exactly. If
      both blocks are adaptive, the canvas is split 50/50. Under "Auto"
      canvas, adaptive falls back to the source aspect ratio (there is
      no fixed canvas to fill).
    • PIPELINE: _compute_hybrid_layout() and _compute_hybrid_block_dims()
      resolve adaptive blocks in both side-by-side and stacked layouts via
      shared _resolve_adaptive_span(). _resolve_aspect_ratio() treats
      "adaptive" as "original" for every call site that has no fixed canvas
      constraint (auto layout, superres prepass, target resolution math).
    • PRESETS: "adaptive" is a per-block option (hybrid_top_aspect /
      hybrid_bottom_aspect). get_job_hash() now also includes merged_aspect
      so jobs differing only in canvas aspect (e.g. "auto" vs fixed) hash
      distinctly.
v8.71 - TrueHDR Middle Gray 44 Default, YouTube HDR .cube MKV Attachment & HDR-to-SDR 3D LUT (2026-11-XX)
    • FEATURE: YouTube HDR Matroska .cube 3D LUT attachment stream. When output
      format is HDR and "Embed .cube LUT in MKV (YouTube HDR)" is enabled,
      embeds the .cube LUT (application/x-cube) as an attachment inside the
      final .mkv container for automated YouTube SDR downconversion.
    • FEATURE: HDR-to-SDR 3D LUT conversion. When output format is SDR and input
      video is HDR, applies tetrahedral 3D LUT interpolation via NVEncC
      (--vpp-colorspace matrix=bt2020nc:bt709,lut3d=...) or FFmpeg
      (lut3d=file=...:interp=tetrahedral) to convert BT.2020 PQ/HLG into BT.709.
      Automatically bypasses when input is SDR.
    • CONFIG: Reverted default NVIDIA TrueHDR Middle Gray to 44 (official NVIDIA default).
v8.70 - Subtitle Sort for Job Queue (2026-11-XX)
    • FEATURE: Added "Subtitle" sort button in Step 2: Processing Jobs toolbar.
      Sorts jobs based on whether they have subtitles attached or not (subtitled
      first on ascending sort, no subtitles first on descending sort), with
      name, preset, and subtitle display tag as secondary tie-breakers.
v8.69 - Add Blank Video at End Feature (2026-11-XX)
    • FEATURE: Added ability to append a blank (black screen with silent audio)
      video tail segment (default 20 seconds) at the end of processed video
      outputs. Configurable via "Add Blank Video at End" checkbox and
      duration field in the Target & Constraints section of the Video tab.
    • PIPELINE: Automatically promotes NVEncC-only jobs to nvencc_with_ffmpeg
      backend when enabled, generating the matching black video and silent
      audio streams in FFmpeg filtergraph before encoding.
v8.68 - NVENC TrueHDR exact color and contrast matching (2026-11-XX)
    • FIX: SDR to HDR conversion via NVEncC TrueHDR no longer applies an
      artificial cinematic look (crushed darks, desaturated colors). The
      TrueHDR filter now explicitly forces neutral parameters (contrast=100,
      saturation=100, middlegray=50) to perfectly match the SDR source.
v8.68 - PCM passthrough into MP4 fix + verification failures fail the job (2026-10-30)
    • FIX: Audio passthrough of PCM sources (e.g. ProRes .mov with pcm_s24le)
      via the temp .mka audio prepass produced MP4s with no moov atom
      ("unsupported channel layout"), i.e. unplayable files. PCM streams are
      now re-encoded to lossless FLAC; other codecs are still stream-copied.
    • FIX: verify_output_file() now raises on ffprobe failure, so broken
      outputs are reported as FAILED instead of SUCCESS.
v8.67 - Batch processing timing & comprehensive summary (2026-10-29)
    • FEATURE: End-to-end timing for batch video processing, starting when
      processing is initiated and continuing until all jobs finish or until
      interrupted via Ctrl+C.
    • FEATURE: Detailed summary output with total duration, wall-clock start/end
      times, and per-file duration, input/output size, resolution, layout,
      encoder backend, and completion status.
    • FEATURE: Graceful Ctrl+C interruption report displaying partial elapsed
      time for active job and summary of completed vs cancelled jobs.
v8.66 - All-Intra (All-I) for NVENC intermediate prepasses (2026-10-29)
    • FEATURE: Added `DEFAULT_NVENC_INTERMEDIATE_ALL_I = True` and setting
      `nvenc_intermediate_all_i` to encode intermediate prepasses (TrueHDR
      and SuperRes) using All-Intra frames (--gop-len 1 --bframes 0).
      Eliminates temporal compression artifacts and provides instant
      downstream seeking at the cost of larger temporary intermediate files.
    • GUI: Added synchronized checkboxes in both the "SDR to HDR" panel
      and the Advanced "GOP & B-Frames" panel.
v8.65 - JSON-detected titles override preset-saved titles + title fallback text (2026-10-22)
    • FIX: title_override_text was persisted into presets, so a title
      detected for one video got frozen into the preset and stamped onto
      every job created from it. _autofill_title_for_job skipped any job
      whose title was non-empty, and the burn step only consulted the JSON
      when the title was empty, so auto-detection never ran for those jobs.
    • PRESETS: title_override_text is now per-job data (like hybrid paths).
      save_preset() blanks it, get_preset() ignores it, and preset
      save/load/apply keep each queued job's own title.
    • PROVENANCE: Jobs track "_title_source" ("detected" / "manual").
      Typing in the Title box marks it manual; clearing it reverts to
      auto. With auto-detect on, JSON overrides any non-manual title; a
      previously detected title is cleared if the JSON no longer matches.
    • FEATURE: New title_fallback_text option ("Fallback" box in the Title
      tab), saved with presets. Burn priority is now: manual title ->
      JSON (if auto-detect on) -> previously detected/legacy title ->
      fallback text. With auto-detect off the JSON is no longer consulted.
v8.64 - Resolution-independent scaling for subtitles, titles, offsets, and blur across all orientations and handlings (2026-10-19)
    • FEATURE: Added compute_resolution_scale_factor(target_w, target_h,
      options) anchored to REF_SHORT_SIDE = 1080.0. For standard canvas
      modes, scale = min(target_w, target_h) / 1080.0 (720p -> 0.667x,
      1080p -> 1.0x, 2160p -> 2.0x, 4320p -> 4.0x). For hybrid auto
      canvases, scale anchors to the primary layout axis (target_h for
      side_by_side, target_w for stacked) / 1080.0.
    • SUBTITLES & TITLES: create_temporary_ass_file() and
      create_title_ass_file() now scale font_size, margin_v/l/r,
      outline_width, shadow_offset_x/y, shadow_blur, seam_h_offset,
      seam_v_offset, title_spacing, title_line_spacing, title_bg_radius,
      and title_bg_pad_x/y by compute_resolution_scale_factor(). Auto
      line-wrapping character limits remain strictly invariant across all
      output resolutions.
    • OFFSETS & BLUR: Pixel-unit ("px") video_offset_x/y,
      hybrid_top/bottom_offset_x/y, hybrid_composite_offset_x/y, and CPU
      gblur sigma now scale by compute_resolution_scale_factor() across
      both FFmpeg and NVEncC pipelines.
    • PIPELINE UNIFICATION: Unified construct_ffmpeg_command's non-hybrid
      resolution calculation with compute_target_resolution_for_options()
      (fixing 4:3/5:4 horizontal aspect ratios and "original" resolution
      handling), passed info_bot to compute_target_resolution_for_options()
      for hybrid-duo auto canvases, and removed :original_size=... overrides
      on FFmpeg subtitles= filters so libass respects PlayResX/PlayResY in
      multi-stage superres passes and external .ass passthrough files.
    • PRESETS: Normalized pre-multiplied 4K/8K subtitle, title, and pixel
      offset values in vid.py.preset.json to their 1080p reference base.
v8.63 - Respect saved burn_subtitles=False in presets and sync queued jobs on preset save (2026-10-19)
    • FIX: v8.62 forced options["burn_subtitles"] = True in
      _create_job_entry and _apply_subtitle_to_job whenever a
      subtitle_path was present. Because promote_input_files_manual,
      promote_input_files_auto (when on_scan_subs is enabled), and
      auto_detect_subs attach a detected .srt path to newly created
      jobs, any job created for a preset with burn_subtitles=False had
      burn_subtitles overwritten back to True. Selecting that job in the
      queue (on_job_select -> update_gui_from_job_options) then re-checked
      "Enable Subtitle Burning" in the GUI. Removed the automatic
      override so options["burn_subtitles"] strictly respects the
      preset/checkbox state.
    • FIX: _save_preset_internal now also updates job["options"] on any
      already-queued jobs in self.processing_jobs that use the saved
      preset name (while preserving per-job hybrid paths and title
      overrides), so clicking a queued job after saving a preset no
      longer reloads stale pre-save options into the GUI.
v8.62 - Prevent hybrid path preset leak + enable burn_subtitles on subtitle presets (2026-10-19)
    • FIX: _create_job_entry mutated the caller's options dict in-place
      with resolved hybrid_top_path and hybrid_bottom_path before
      copy.deepcopy(options), causing per-job file paths to leak into
      vid.py.preset.json when presets were saved. _create_job_entry now
      deep-copies options upfront, and WorkflowPresetManager strips
      per-job hybrid_top_path / hybrid_bottom_path on load and save.
    • PRESETS: Enabled burn_subtitles on Hybrid Duo Horz subtitle presets
      and cleared leaked hybrid_top_path / hybrid_bottom_path entries in
      vid.py.preset.json.
v8.61 - Hybrid-duo dedup no longer swallows subtitle-triggered jobs (2026-10-08)
    • FIX: _create_job_entry's hybrid-duo duplicate guard compared only
      the resolved video path and the options hash, neither of which
      contains subtitle_path. When a hybrid-duo preset matched two
      subtitles for the same source (e.g. the default .srt and its
      -cn sibling), the first job was created and the second was
      silently discarded with "[INFO] Skipping duplicate Hybrid Duo
      file". The guard now also compares subtitle_path, so distinct
      subtitle attachments on the same resolved source are kept as
      separate jobs while an actual repeat add of the same
      video/options/subtitle triple is still suppressed.
    • AFFECTED: every hybrid-duo preset with on_scan_subs enabled
      that matches more than one suffix against the same pair.
    • UNAFFECTED: non-hybrid-duo presets, which never had this guard;
      they already created one job per detected subtitle.
v8.60 - Correct ngx-vsr --vpp-resize token (2026-10-04)
    • FIX: format_stage_resize_algo() emitted an NVEncC --vpp-resize
      value of "ngx,vsr-quality=N" for the ngx-vsr algorithm. NVEncC's
      --vpp-resize accepts "ngx-vsr" as the algorithm name; "ngx" alone
      is rejected with:
          Error: Invalid value "ngx" for "--vpp-resize"
          Option value should be one of below...
          ..., nvvfx-superres, ngx-vsr, libplacebo-...
      Any job whose main Upscale Algo, stage1_upscale_algo, or
      stage2_upscale_algo resolved to ngx-vsr would abort at the NVEncC
      encode step. The emitted token is now "ngx-vsr,vsr-quality=N".
    • AFFECTED: presets that set "upscale_algo": "ngx-vsr",
      "stage1_upscale_algo": "ngx-vsr", or "stage2_upscale_algo":
      "ngx-vsr". In the shipped preset file the only entry that hits
      this is "AV1 8K - HDR" (stage2_upscale_algo = "ngx-vsr"); all
      other presets use nvvfx-superres, bicubic, or lanczos.
v8.59 - Multi-stage upscaling toggle + per-stage algorithms (2026-09-25)
    • FEATURE: New "Multi-stage SuperRes (>2x)" checkbox on the Upscale
      Algo row in Format & Quality. It controls the automatic chaining
      added in v8.28/v8.29, where an upscale beyond ~2x is split into
      two passes (e.g. 1080p → 4K → 8K).
    • FEATURE: A "Multi-stage Upscaling" box exposes Stage 1 (the
      intermediate hop, half the final target) and Stage 2 (the final
      NVEncC pass) independently. Each stage has its own algorithm
      (nearest, bilinear, bicubic, lanczos, spline36, nvvfx-superres,
      ngx-vsr) and, for the AI upscalers, its own level (NVVFX SuperRes
      mode 0/1, NGX VSR quality 1-4). Any mix is allowed: bicubic → 4K
      then nvvfx-superres → 8K, two different AI upscalers, or AI →
      classical. Classical algorithms have no level in this pipeline.
      The box sits directly below the NVVFX SuperRes Mode / NGX VSR
      Quality row and is shown only while the "Multi-stage SuperRes
      (>2x)" checkbox is on.
    • DEFAULT: Both stage pickers and both level pickers sit on "Same as
      main control" and inherit the Upscale Algo / NVVFX SuperRes Mode /
      NGX VSR Quality values, so existing presets, saved jobs, and
      per-job options that predate this version keep the v8.28+
      behavior byte-for-byte.
    • OFF: _resolve_multi_stage_config() reports no intermediate, so no
      backend promotion to 'nvencc_with_ffmpeg' and no NVEncC prepass
      are performed. NVEncC is handed the full ratio in a single pass.
      Faster, but ratios beyond the AI upscaler's rated ~2x ceiling may
      fail or degrade. A new [INFO] line names the source, the target,
      and the ratio the single pass will attempt (this replaces the >2x
      popup warning that v8.28 removed).
    • PIPELINE: _multi_stage_superres_info() is now a wrapper around
      _resolve_multi_stage_config(), the single source of truth for the
      chain decision. It records the plan in options["_multi_stage_plan"];
      _nvvfx_superres_preprocess() takes explicit algo/level arguments;
      construct_nvencc_command() builds its --vpp-resize from the
      resolved stage-2 algorithm; construct_ffmpeg_command() uses the
      stage-1 algorithm for the intermediate scale (a classical stage 1
      is done by FFmpeg, an AI stage 1 by the NVEncC prepass).
    • GUARD: A chain is skipped when neither stage is an AI upscaler
      (two classical scale passes add nothing) and still skipped for
      hybrid-stacked layouts. The downscale fallback for the AI
      upscalers now compares against the geometry NVEncC actually
      receives, not the original source dimensions.
    • OPTION: persisted as 'multi_stage_superres', 'stage1_upscale_algo',
      'stage1_upscale_level', 'stage2_upscale_algo', and
      'stage2_upscale_level' (GUI, presets, per-job options, job hash).
      The AI entries appear only on an NVEncC-backed encoder backend.
    • UX: The "Multi-stage SuperRes (>2x)" checkbox is enabled on any
      NVEncC-backed encoder backend (nvencc_only, nvencc_with_ffmpeg,
      nvencc_video_with_ffmpeg_audio), so it can be checked ahead of
      choosing an AI upscaler or left checked in a preset. It stays
      disabled on ffmpeg_only / CPU software, where the AI upscalers are
      not offered at all.
    • UX: The Multi-stage Upscaling box visibility follows that checkbox
      alone -- on shows the box, off hides it -- so the state can be
      prepared before an AI upscaler is selected. The chain itself still
      needs an NVEncC backend plus an AI upscaler at either stage; the
      decision lives in the render path, and the stage dropdowns are
      limited to the algorithms the current backend can actually run.
    • UX: All AI-upscaler controls now live in one "Super Resolution &
      AI Upscaling" group placed directly below the Upscale Algo row
      (plain pack order: resolution row, Upscale Algo row + the
      Multi-stage SuperRes (>2x) checkbox, this group, then Output
      Format). Inside the group: NVVFX SuperRes Mode / NGX VSR Quality,
      then the Multi-stage Upscaling box while the checkbox is on, then
      the denoise row. The per-stage sub-options therefore sit one line
      under the checkbox instead of at the bottom of the panel.
    • UX: The NGX VSR Quality dropdowns (main control and both per-stage
      Level pickers) show what each level means instead of a bare
      number: 1 = Lowest quality, lowest GPU load; 2 = Medium;
      3 = High - usually the recommended/default balance; 4 = Ultra/
      highest quality, highest GPU cost. Only the label changed: the
      stored option, the preset value, the job hash, and the NVEncC
      argument all remain the bare number.
    • FIX: Selecting an NGX VSR Quality entry no longer clears the
      dropdown list. The selection handler used to write the bare number
      into the option variable and then re-enter the display sync, which
      briefly wrote the descriptive label back into the same variable the
      readonly combobox reads from. The sync now sets the combobox text
      directly and never touches the variable, and the handler re-asserts
      the entry list, so the same dropdown keeps working across repeated
      selections. A label that leaked into a saved preset is repaired on
      load.
    • FIX: The descriptive text can no longer go missing from the Mode /
      Quality / Level dropdowns. The bare codes ("0"/"1"/"1".."4") live in
      the option variables while the widgets must show labels, and setting
      the text only from the call sites that happened to know about it was
      fragile: Tk could blank a readonly combobox when its values list was
      reconfigured or when a selection landed after the update. Every
      configured combobox is now re-asserted once the event loop is idle
      (_start_combo_label_watch / _schedule_combo_label_sync), so the
      label always wins regardless of the order those events arrive in.
    • FEATURE: NVVFX SuperRes now exposes BOTH of its parameters, fully
      labelled, at the main control and at each multi-stage hop.
      superres-mode entries read "0 (Quality-priority)" and
      "1 (Performance-priority)"; the stored option stays the bare
      "0"/"1". superres-strength is a 0.0-1.0 float entered as free text
      behind a "Specify" checkbox. With Specify off the parameter is
      omitted from --vpp-resize entirely and NVEncC's own default
      applies, so nothing changes for presets or jobs that never touch
      it. Per-stage strengths inherit the main value unless their own
      Specify box is ticked; typing "off" in a ticked stage field sends
      no strength for that hop only.
    • OPTION: new keys 'nvenc_superres_strength',
      'stage1_upscale_strength', and 'stage2_upscale_strength' (GUI,
      presets, per-job options, job hash). 'nvenc_superres_strength'
      defaults to empty ("not specified"); the per-stage keys default to
      "source" (inherit).
    • VALIDATION: an out-of-range or non-numeric strength is rejected
      with a warning and never reaches the command line. Combining
      superres-strength with superres-mode=1 (Performance-priority)
      prints a warning, because the strength parameter is documented for
      Quality-priority mode.
    • FIX: The Mode / Quality dropdowns can no longer leak their display
      text into a saved preset. A preset written while the labels were
      being round-tripped through the option variable stored
      "0 (Quality-priority)" instead of "0" (and the NGX equivalent),
      which then showed up in the GUI as the mode/quality value.
      get_current_gui_options() now normalizes both fields on read via
      option_value_from_label(), so presets, job options, and the job hash
      only ever receive the bare code; resolve_stage_upscale_level() was
      already label-tolerant for reads. The two affected preset entries in
      vid.py.preset.json are repaired in place.
v8.38 - Reuse source Dolby Vision RPU when possible (2026-09-25)
    • FEATURE: _generate_dolby_vision_rpu now checks whether the
      source already carries a Dolby Vision RPU (HEVC in an
      MP4/MKV container or Annex-B elementary stream). When it
      does, and the pipeline does not alter pixel luminance, the
      existing RPU is extracted with dovi_tool and cm_analyze is
      skipped entirely. Saves both the analysis time and the
      disk I/O of the YUV dump.
    • SAFETY: Reuse is blocked when any of these are active:
      resize, sharpening, LUT, subtitle/title burn-in, FRUC,
      SDR-to-HDR, hybrid layouts, or a background effect. In
      those cases the source RPU no longer describes the output
      pixels, and cm_analyze is run as before.
    • NOTE: Detection and extraction both go through dovi_tool.
      The RPU is the only piece reused; every other stage of the
      pipeline (superres, encode, muxing) is unchanged.
v8.37 - Direct ProRes handoff to cm_analyze (2026-09-25)
    • CHANGE: For HDR→DV jobs whose source is already ProRes,
      _generate_dolby_vision_rpu now hands the source file
      directly to cm_analyze instead of dumping ~93 GB/10min
      of raw yuv420p10le at 1080p24 (~370 GB at 4K). Chapter-
      split jobs get a ProRes-to-ProRes trim first. Non-ProRes
      sources keep the YUV dump path and its disk preflight.
    • NOTE: cm_analyze natively supports ProRes .mov per Dolby.
      Analysis stays CUDA-accelerated; only the decode moves
      from FFmpeg readback to CPU ProRes decode (Dolby's
      ProRes library is not GPU-accelerated on Windows).
v8.35 - NVVFX SuperRes on ProRes/DNxHR + hybrid-duo (2026-09-24)
    • FIX: _nvvfx_superres_preprocess hardcoded --avhw (NVDEC),
      which only accelerates H.264/HEVC/AV1/VP9/MPEG-2/VC-1.
      ProRes and DNxHR sources failed at the reader with
      'avcuvid: codec prores(yuv422p10le) unable to decode by
      cuvid'. The prepass is now codec-aware, matching
      construct_nvencc_command().
    • FIX: Multi-stage superres on hybrid-duo prepassed only the
      top source; bottom was lanczos'd by the FFmpeg stage.
      Both legs are now prepassed to half-block dimensions.
    • FIX: construct_ffmpeg_command's hybrid branch ignored
      _preproc_scale_override, so the composite was built at the
      full target and then superres'd again by NVEncC.
    • FALLBACK: hybrid-stacked skips multi-stage superres.
    • UX: The stale 'FFmpeg pre-scales to X (lanczos)' INFO
      message now describes the actual NVEncC prepass pipeline.

v8.29 - Every upscale stage now uses NVVFX SuperRes (2026-09-24)
    • CHANGE: Multi-stage superres (>2x ratios) now uses NVEncC
      nvvfx-superres (or ngx-vsr) for BOTH hops instead of FFmpeg
      lanczos for the first hop. Example: 1080p → 8K becomes
      1080p --superres--> 4K --superres--> 8K. The FFmpeg
      preprocessor (subtitles, sharpening, FRUC, LUT, denoise) still
      runs between the two superres passes, with its scaling step
      reduced to a near-no-op.
    • TRADE-OFF: Multi-stage superres jobs are now slower (one extra
      NVEncC superres pass at the intermediate resolution) but every
      pixel of every upscale is touched by the AI upscaler.
    • KNOWN LIMITATION: Interlaced sources are not deinterlaced before
      the first superres pass. NVEncC has no auto-deinterlace for
      superres. Enable FRUC or avoid superres for interlaced inputs.
    • SUPERSEDED (v8.59): The "both hops use the same AI upscaler"
      rule is now the DEFAULT rather than a hard rule. The
      "Multi-stage Upscaling" box lets stage 1 and stage 2 each pick
      their own algorithm and AI level.
v8.30 - TrueHDR preprocessor at source resolution (2026-09-24)
    • CHANGE: SDR→HDR (non-DV) now runs TrueHDR as a dedicated
      preprocessor pass at source resolution instead of inline on
      the upscaled frame. NGX TrueHDR cost scales with pixel count,
      so a 1080p→8K job now pays ~16x less TrueHDR work, and a
      1080p→4K job pays ~4x less. This matches the DV path's
      existing behavior.
    • FEATURE: `_truehdr_preprocess` now honors seek_start /
      seek_duration, so chapter-split SDR→HDR jobs no longer
      re-encode the entire source for every chapter.
    • FIX: The FFmpeg preprocessor and the NVVFX SuperRes prepass
      now tag their output as HDR when they run AFTER the TrueHDR
      preprocessor, instead of always tagging as SDR.
v8.32 - cm_analyze now receives raw YUV420p10le (2026-09-24)
    • FIX: Dolby Vision analysis. cm_analyze 5.6.x does not accept
      HEVC elementary streams (.hevc, .265, .h265 all fail with
      "format for extension 'X' not found"), nor MKV, nor MXF
      produced by FFmpeg. The only input it accepts from this
      pipeline is a raw YUV file whose filename encodes the frame
      geometry: <name>_<W>x<H>_<bits>bit_<sub>p_<endian>.yuv.
      The RPU generator now dumps YUV420p10le instead of
      extracting an HEVC elementary stream, and passes
      --source-format "pq bt2020". Verified against cm_analyze
      5.6.4 build 8afde90.
    • DISK NOTE: The YUV intermediate is large (~11 GB per 30s
      of 1080p10-bit, ~44 GB per 30s of 4K10-bit). It is deleted
      immediately after cm_analyze finishes, but jobs on long 4K
      material need that much free space on the output drive.
    • FIX: Dolby Vision RPU generation now honors seek_start /
      seek_duration, so chapter-split DV jobs analyze the correct
      frame range rather than the whole source.
v8.28 - Automatic multi-stage superres chaining (2026-09-24)
    • FEATURE: nvvfx-superres and ngx-vsr now handle ratios >2x
      automatically. When the requested linear upscale exceeds the
      ~2x single-pass ceiling, the pipeline promotes the backend to
      nvencc_with_ffmpeg, uses the FFmpeg preprocessor (lanczos) to
      scale the source up to exactly half the final target, then lets
      NVEncC superres complete the final 2x pass. Example: 1080p →
      8K becomes 1080p --lanczos--> 4K --superres--> 8K.
    • REMOVED: The nvvfx-superres >2x popup warning from v8.27.
      Multi-stage chaining replaces it. Console INFO lines report the
      promotion and the intermediate resolution per job.
v8.27 - Preprocessor CUDA surface fix + cm_analyze extraction (2026-09-24)
    • FIX: FFmpeg preprocessor backend no longer leaves frames on a CUDA
      surface when the encoder expects a CPU pixel format. The non-hybrid
      path now mirrors the hybrid path and terminates the filter graph on
      CPU frames (hwdownload + format) when backend == "preprocess" or the
      encoder is CPU-software. Resolves "Impossible to convert between the
      formats supported by the filter 'Parsed_hwupload_cuda' and the filter
      'auto_scale'" (exit -40) for Ambient/Pixelate/Blur backgrounds on the
      nvencc_with_ffmpeg backend.
    • FIX: cm_analyze now receives a raw HEVC elementary stream. Any
      container input (.mp4/.mkv/.mov/.webm/.m4v) is first demuxed to a
      temporary .hevc via FFmpeg copy. Resolves "cm_analyze: ERROR format
      for extension 'mp4' not found" for SDR→HDR + Dolby Vision jobs.
    • VALIDATION: nvvfx-superres now warns when the requested upscale ratio
      exceeds ~2× (its rated ceiling), suggesting bicubic/lanczos instead.
v8.26 - SDR to HDR (NVENC TrueHDR) + Hybrid DV composite analysis (2026-09-24)
    • FEATURE: "Convert SDR to HDR (NVENC AI)" checkbox. Uses the RTX Video SDK
      via NVEncC --vpp-ngx-truehdr to expand SDR into HDR10 PQ. Requires an
      NVEncC backend. HLG output is blocked (TrueHDR produces PQ only).
    • FEATURE: SDR→HDR working-resolution dropdown ("source" or "1080p").
    • FIX: Hybrid DV correctness. The Dolby Vision RPU is now generated from
      the composited frame (after FFmpeg stacking), not the source file. L1/L2
      metadata now describes the actual pixels that play back.
    • FIX: FFmpeg preprocessor intermediate now carries color tags sourced
      from the active color preset. Previously untagged.
    • FIX: cm_analyze now receives a raw HEVC elementary stream extracted
      from the preprocessor output. Container extensions are rejected by
      cm_analyze by design.
    • FIX: Hybrid-duo color-transfer mismatch now detected at job creation.
    • FIX: FRUC is blocked when DV output is combined with hybrid layouts
      (frame count vs RPU mismatch).
    • FIX: DV XML/RPU filename now derived from the job basename rather than
      the temp intermediate.
    • VALIDATION: HLG sources are blocked for DV output. ffmpeg_only + hybrid
      + DV is blocked (no intermediate).
    • KNOWN LIMITATIONS: L5 offsets are always written as 0,0,0,0 for hybrid
      DV (correct only for crop/stretch hybrid presets). Subtitle burn-in
      happens before DV analysis; bright subtitles may register as L1 outliers.
    • DOCUMENTED: Disk space and analysis duration for SDR→HDR and hybrid DV
      intermediates. Hybrid-duo audio comes from the top file only.
v8.25 - Per-Track Loudness Scope + Eclipsa Topology Fix (2026-09-19)
    • FEATURE: "Apply Loudness Processing To" group at the top of the Loudness
      tab. Four independent scope checkboxes:
          Mono tracks
          Stereo tracks (Standard Downmix + Sofalizer)
          5.1 Surround bed
          Eclipsa / IAMF streams
      Unchecked families pass through unaffected. Defaults are all-on so
      existing presets and workflows are unaffected.
    • FIX: Eclipsa/IAMF loudness topology. Previously the loudness chain was
      applied independently to each of the 5 IAMF streams (front, back, top,
      center, LFE). Because acompressor/loudnorm are dynamic per-stream, this
      destroyed the surround image — each pair got its own gain curve. Now the
      chain is applied ONCE to the full 5.1.2 bed before splitting into IAMF
      streams, preserving spatial coherence.
    • UX: `_auto_loudness_chain` now takes a `track_kind` argument and returns
      an empty chain when the family is scoped out.
v8.24 - Delivery Targets, Auto-Detect Audio, 15-Speaker Grid (2026-09-19)
    • FEATURE: Delivery Target dropdown on Audio tab:
          Custom / YouTube: Stereo / YouTube: Stereo + 5.1 /
          YouTube: Stereo + Eclipsa / Archival
    • FEATURE: Auto-detect source channel count. Mono→stereo dupe,
      stereo→re-encode, >=6ch→Sofalizer binaural or + 5.1 bed.
    • FEATURE: Speaker grid expanded from 8 to 15 fields.
    • FEATURE: Archival passthrough warns on non-YT codecs.
    • COMPAT: Old presets default to Custom target.
v8.23.2 - CUDA Graph Working Format Fix (2026-09-19)
    • FIX: Ambient/Pixelate/Blur background paths no longer crash on 10-bit
           sources. Working format now chosen from the OUTPUT (HDR→p010le,
           SDR→nv12) instead of source bit depth.
"""
import os
import subprocess
import shutil
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font, colorchooser, simpledialog
from tkinterdnd2 import TkinterDnD, DND_FILES
import unicodedata
from ftfy import fix_text
import threading
import sys
import math
import argparse
import tempfile
import atexit
import re
import copy
import time
import glob
import textwrap
import hashlib
from collections import Counter, deque
from fractions import Fraction
from contextlib import contextmanager
import signal

# -------------------------- Configuration / Constants --------------------------
SUPPORTED_VIDEO_EXTS = {'.mp4', '.mkv', '.mov', '.avi', '.webm', '.flv', '.wmv', '.m4v', '.ts', '.mts'}
FFMPEG_CMD = os.environ.get("FFMPEG_PATH", "ffmpeg")
FFPROBE_CMD = os.environ.get("FFPROBE_PATH", "ffprobe")
NVENCC_CMD = os.environ.get("NVENCC_PATH", "NVEncC64")
CM_ANALYZE_CMD = os.environ.get("CM_ANALYZE_PATH", "cm_analyze")
DOVI_TOOL_CMD = os.environ.get("DOVI_TOOL_PATH", "dovi_tool")

AUDIO_SAMPLE_RATE = 48000
MONO_BITRATE_K = 128
STEREO_BITRATE_K = 384
SURROUND_BITRATE_K = 512
PASSTHROUGH_NORMALIZE_BITRATE_K = 192
IAMF_STREAM_BITRATE_K = 128

DEFAULT_LUT_PATH = r"F:\GitHub\Small-Scripts\LUT\5-NBCU_PQ2SDR_DL_RESOLVE17-VRT_v1.2.cube"
DEFAULT_HDR_TO_SDR_LUT = True
DEFAULT_HDR_EMBED_LUT = True
DEFAULT_HDR_LUT_PATH = DEFAULT_LUT_PATH
DEFAULT_SOFA_PATH = r"C:\Users\Feureau\AppData\Roaming\mpv\D1_48K_24bit_256tap_FIR_SOFA.sofa"
DEFAULT_SOFA_GAIN = "0.0"
DEFAULT_SOFA_NORMALIZE = True
DEFAULT_SOFA_LIMITER = True
DEFAULT_SOFA_LIMITER_LIMIT = "-0.5"

DEFAULT_SOFA_SPEAKER_AZIMUTHS = {
    "FL": "30",  "FR": "330", "FC": "0",
    "SL": "90",  "SR": "270",
    "BL": "150", "BC": "180", "BR": "210",
    "LFE": "0",
    "TFL": "30", "TFC": "0",  "TFR": "330",
    "TBL": "150","TBC": "180","TBR": "210",
}
SOFA_SPEAKER_ORDER = [
    "FL", "FR", "FC", "SL", "SR", "BL", "BC", "BR", "LFE",
    "TFL", "TFC", "TFR", "TBL", "TBC", "TBR",
]
DEFAULT_SOFA_SPEAKERS = "|".join(
    f"{n} {DEFAULT_SOFA_SPEAKER_AZIMUTHS[n]}" for n in SOFA_SPEAKER_ORDER
)

DELIVERY_TARGET_CUSTOM            = "Custom (Manual Tracks)"
DELIVERY_TARGET_YT_STEREO         = "YouTube: Stereo"
DELIVERY_TARGET_YT_STEREO_51      = "YouTube: Stereo + 5.1"
DELIVERY_TARGET_YT_STEREO_ECLIPSA = "YouTube: Stereo + Eclipsa"
DELIVERY_TARGET_ARCHIVAL          = "Archival (Passthrough)"
DELIVERY_TARGET_LABELS = [
    DELIVERY_TARGET_CUSTOM,
    DELIVERY_TARGET_YT_STEREO,
    DELIVERY_TARGET_YT_STEREO_51,
    DELIVERY_TARGET_YT_STEREO_ECLIPSA,
    DELIVERY_TARGET_ARCHIVAL,
]
DELIVERY_TARGET_LOOKUP = {
    DELIVERY_TARGET_CUSTOM:            "custom",
    DELIVERY_TARGET_YT_STEREO:         "youtube_stereo",
    DELIVERY_TARGET_YT_STEREO_51:      "youtube_stereo_51",
    DELIVERY_TARGET_YT_STEREO_ECLIPSA: "youtube_stereo_eclipsa",
    DELIVERY_TARGET_ARCHIVAL:          "archival",
}
DELIVERY_TARGET_REVERSE = {v: k for k, v in DELIVERY_TARGET_LOOKUP.items()}
DEFAULT_DELIVERY_TARGET = "custom"

YT_COMPATIBLE_CODECS = {"aac", "opus", "libopus", "eac3", "flac"}

TRIGGER_SOURCE_HDR_FILTER_ANY = "Any Source"
TRIGGER_SOURCE_HDR_FILTER_SDR = "SDR Only"
TRIGGER_SOURCE_HDR_FILTER_HDR = "HDR Only"
TRIGGER_SOURCE_HDR_FILTERS = [
    TRIGGER_SOURCE_HDR_FILTER_ANY,
    TRIGGER_SOURCE_HDR_FILTER_SDR,
    TRIGGER_SOURCE_HDR_FILTER_HDR,
]
TRIGGER_SOURCE_HDR_FILTER_LOOKUP = {
    TRIGGER_SOURCE_HDR_FILTER_ANY: "any",
    TRIGGER_SOURCE_HDR_FILTER_SDR: "sdr_only",
    TRIGGER_SOURCE_HDR_FILTER_HDR: "hdr_only",
}
TRIGGER_SOURCE_HDR_FILTER_REVERSE = {v: k for k, v in TRIGGER_SOURCE_HDR_FILTER_LOOKUP.items()}
DEFAULT_TRIGGER_SOURCE_HDR_FILTER = "any"
DEFAULT_TRIGGER_REQUIRE_CHAPTERS = False

TRIGGER_ORIENT_ANY = "Any"
TRIGGER_ORIENT_HORZ = "Horizontal (W > H)"
TRIGGER_ORIENT_VERT = "Vertical (W < H)"
TRIGGER_ORIENT_SQUARE = "Square (W = H)"
TRIGGER_ORIENT_SAME = "Same as Top"
TRIGGER_ORIENT_DIFF = "Different from Top"

TRIGGER_SOURCE_ORIENT_FILTERS = [
    TRIGGER_ORIENT_ANY,
    TRIGGER_ORIENT_HORZ,
    TRIGGER_ORIENT_VERT,
    TRIGGER_ORIENT_SQUARE,
]
TRIGGER_SOURCE_ORIENT_LOOKUP = {
    TRIGGER_ORIENT_ANY: "any",
    TRIGGER_ORIENT_HORZ: "horizontal",
    TRIGGER_ORIENT_VERT: "vertical",
    TRIGGER_ORIENT_SQUARE: "square",
}
TRIGGER_SOURCE_ORIENT_REVERSE = {v: k for k, v in TRIGGER_SOURCE_ORIENT_LOOKUP.items()}
DEFAULT_TRIGGER_SOURCE_ORIENT_FILTER = "any"

TRIGGER_DUO_BOT_ORIENT_FILTERS = [
    TRIGGER_ORIENT_ANY,
    TRIGGER_ORIENT_HORZ,
    TRIGGER_ORIENT_VERT,
    TRIGGER_ORIENT_SQUARE,
    TRIGGER_ORIENT_SAME,
    TRIGGER_ORIENT_DIFF,
]
TRIGGER_DUO_BOT_ORIENT_LOOKUP = {
    TRIGGER_ORIENT_ANY: "any",
    TRIGGER_ORIENT_HORZ: "horizontal",
    TRIGGER_ORIENT_VERT: "vertical",
    TRIGGER_ORIENT_SQUARE: "square",
    TRIGGER_ORIENT_SAME: "same_as_top",
    TRIGGER_ORIENT_DIFF: "diff_from_top",
}
TRIGGER_DUO_BOT_ORIENT_REVERSE = {v: k for k, v in TRIGGER_DUO_BOT_ORIENT_LOOKUP.items()}
DEFAULT_TRIGGER_DUO_BOT_ORIENT_FILTER = "any"


def classify_video_orientation(info):
    """Classify a probed video's frame dimensions as 'horizontal', 'vertical', 'square', or 'unknown'."""
    try:
        w = int((info or {}).get("width") or 0)
        h = int((info or {}).get("height") or 0)
    except (TypeError, ValueError):
        return "unknown"
    if w <= 0 or h <= 0:
        return "unknown"
    if w > h:
        return "horizontal"
    if w < h:
        return "vertical"
    return "square"

DEFAULT_RESOLUTION = "2160p"
DEFAULT_UPSCALE_ALGO = "bicubic"
DEFAULT_OUTPUT_FORMAT = "sdr"
DEFAULT_DOVI_MASTERING_ID = "21"
DEFAULT_DOVI_ANALYSIS_TUNING = "-1"
DEFAULT_DOVI_KEEP_XML = True
DEFAULT_SDR_TO_HDR = False
DEFAULT_SDR_TO_HDR_WORKING_RES = "source"
DEFAULT_TRUEHDR_PIPELINE = "auto"
DEFAULT_TRUEHDR_CONTRAST = "100"
DEFAULT_TRUEHDR_SATURATION = "100"
DEFAULT_TRUEHDR_MIDDLEGRAY = "44"
DEFAULT_VIDEO_CODEC = "h264"
DEFAULT_ENCODER_BACKEND = "ffmpeg_only"
DEFAULT_NVENC_SUPERRES_MODE = "1"
# v8.59: NVVFX SuperRes strength (0.0 - 1.0 float). Empty means "not
# specified", in which case the superres-strength token is omitted from
# --vpp-resize entirely and NVEncC's own default applies. That keeps every
# command line identical to the pre-strength build until the user opts in.
DEFAULT_NVENC_SUPERRES_STRENGTH = ""
DEFAULT_NVENC_NVVFX_DENOISE = False
DEFAULT_NVENC_NVVFX_DENOISE_STRENGTH = "0"

DEFAULT_NVENC_DENOISE_KNN = False
DEFAULT_NVENC_DENOISE_KNN_RADIUS = "3"
DEFAULT_NVENC_DENOISE_KNN_STRENGTH = "0.08"
DEFAULT_NVENC_DENOISE_KNN_LERP = "0.20"
DEFAULT_NVENC_DENOISE_KNN_TH_LERP = "0.80"

DEFAULT_NVENC_DENOISE_PMD = False
DEFAULT_NVENC_DENOISE_PMD_APPLY_COUNT = "2"
DEFAULT_NVENC_DENOISE_PMD_STRENGTH = "100.00"
DEFAULT_NVENC_DENOISE_PMD_THRESHOLD = "100.00"

DEFAULT_NVENC_DENOISE_NLMEANS = False
DEFAULT_NVENC_DENOISE_NLMEANS_SIGMA = "0.005"
DEFAULT_NVENC_DENOISE_NLMEANS_H = "0.05"

DEFAULT_NVENC_DENOISE_DCT = False
DEFAULT_NVENC_DENOISE_DCT_STEP = "2"
DEFAULT_NVENC_DENOISE_DCT_SIGMA = "4.0"

DEFAULT_NVENC_DENOISE_FFT3D = False
DEFAULT_NVENC_DENOISE_FFT3D_SIGMA = "1.00"
DEFAULT_NVENC_DENOISE_FFT3D_AMOUNT = "1.00"

DEFAULT_NVENC_DENOISE_CONV3D = False
DEFAULT_NVENC_DENOISE_CONV3D_MATRIX = "standard"
DEFAULT_NVENC_DENOISE_CONV3D_FAST = False

DEFAULT_NVENC_NGX_VSR_QUALITY = "1"
# v8.59: chain two NVVFX SuperRes / NGX VSR passes when the requested
# upscale exceeds their ~2x single-pass ceiling. True preserves the
# v8.28+ behavior; False attempts the whole jump in one superres pass.
DEFAULT_MULTI_STAGE_SUPERRES = True
# v8.59: per-stage upscale overrides for multi-stage mode. Both the
# algorithm and its level default to "source", meaning "inherit the main
# Upscale Algo / NVVFX SuperRes Mode / NGX VSR Quality controls", so
# every preset and queued job that predates this feature keeps the
# exact same two-pass command lines.
STAGE_UPSCALE_INHERIT = "source"
DEFAULT_STAGE_UPSCALE_ALGO = STAGE_UPSCALE_INHERIT
DEFAULT_STAGE_UPSCALE_LEVEL = STAGE_UPSCALE_INHERIT
# Per-stage NVVFX SuperRes strength. "source" inherits the main strength
# control; an empty value means "do not specify strength for this hop".
DEFAULT_STAGE_UPSCALE_STRENGTH = STAGE_UPSCALE_INHERIT
# Algorithms accepted at either stage. The AI upscalers are filtered out
# at the GUI level when the encoder backend cannot drive NVEncC.
STAGE_UPSCALE_ALGOS = ("nearest", "bilinear", "bicubic", "lanczos",
                       "spline36", "nvvfx-superres", "ngx-vsr")
# Label shown in the per-stage dropdowns for the inherit sentinel.
STAGE_UPSCALE_INHERIT_LABEL = "Same as main control"
CLASSICAL_UPSCALE_ALGOS = ("nearest", "bilinear", "bicubic", "lanczos", "spline36")
AI_UPSCALE_ALGOS = ("nvvfx-superres", "ngx-vsr")
# Level dropdown values per AI algorithm. Classical algorithms have no
# tunable level anywhere in this pipeline, so their list is empty.
STAGE_UPSCALE_LEVELS = {
    "nvvfx-superres": ["0", "1"],
    "ngx-vsr": ["1", "2", "3", "4"],
}
# v8.59: dropdown labels for the NGX VSR quality levels. The stored
# option value stays the bare number ("1".."4"), because that is what
# NVEncC receives as vsr-quality and what presets already contain; only
# the visible text carries the meaning. NGX_VSR_LEVEL_NOTE has one line
# per level for the tooltip below.
NGX_VSR_LEVEL_LABELS = {
    "1": "1 (Lowest quality, lowest GPU load)",
    "2": "2 (Medium)",
    "3": "3 (High - recommended balance)",
    "4": "4 (Ultra/highest quality, highest GPU cost)",
}
NGX_VSR_LEVEL_NOTE = (
    "NGX VSR quality:\n"
    "1 = Lowest quality, lowest GPU load\n"
    "2 = Medium\n"
    "3 = High - usually the recommended/default balance\n"
    "4 = Ultra/highest quality, highest GPU cost")
# v8.59: NVVFX SuperRes exposes TWO parameters, and both are labelled.
# superres-mode picks the priority of the whole pass; the stored option
# stays the bare "0"/"1" that NVEncC receives. superres-strength is a
# 0.0-1.0 float entered as free text behind a "Specify" checkbox.
NVVFX_SUPERRES_MODE_LABELS = {
    "0": "0 (Quality-priority)",
    "1": "1 (Performance-priority)",
}
NVVFX_SUPERRES_MODE_NOTE = (
    "NVVFX SuperRes mode:\n"
    "0 = Quality-priority mode\n"
    "1 = Performance-priority mode")
NVVFX_SUPERRES_STRENGTH_NOTE = (
    "NVVFX SuperRes strength: floating point 0.0 - 1.0.\n"
    "Tick Specify to send superres-strength=<value>; leave it unticked "
    "to omit the parameter entirely and use NVEncC's own default.\n"
    "Both per-stage Strength controls inherit this value unless their "
    "own Specify box is ticked; type off there to send no strength for "
    "that hop only.\n"
    "Note: strength is normally paired with mode 0 (Quality-priority); "
    "combining it with mode 1 prints a warning.")
NVVFX_SUPERRES_STRENGTH_RANGE = (0.0, 1.0)
# Per-stage sentinel for "explicitly send no superres-strength for this
# hop", as opposed to "source" (inherit the main strength).
STAGE_STRENGTH_OFF = "off"
DEFAULT_MAX_SIZE_MB = 0
DEFAULT_MAX_DURATION = 0
DEFAULT_ORIENTATION = "horizontal + vertical"
DEFAULT_HYBRID_LAYOUT = "auto"
DEFAULT_HYBRID_SWAP_SOURCES = False
DEFAULT_ASPECT_MODE = "crop"
DEFAULT_PAD_COLOR = "#000000"
DEFAULT_PIXELATE_MULTIPLIER = "16"
DEFAULT_PIXELATE_BRIGHTNESS = "-0.4"
DEFAULT_PIXELATE_SATURATION = "0.6"
DEFAULT_BLUR_SIGMA = "30"
DEFAULT_BLUR_STEPS = "1"
DEFAULT_AMBIENT_SPREAD = "2"
DEFAULT_AMBIENT_ENGINE = "gpu"
DEFAULT_HYBRID_TOP_MODE = "pad"
DEFAULT_HYBRID_BOTTOM_MODE = "crop"
DEFAULT_HYBRID_BLOCK_OFFSET_UNITS = "px"
DEFAULT_HYBRID_TOP_OFFSET_X = "0"
DEFAULT_HYBRID_TOP_OFFSET_Y = "0"
DEFAULT_HYBRID_BOTTOM_OFFSET_X = "0"
DEFAULT_HYBRID_BOTTOM_OFFSET_Y = "0"
DEFAULT_HYBRID_TOP_PAD_COLOR = "#000000"
DEFAULT_HYBRID_BOTTOM_PAD_COLOR = "#000000"
DEFAULT_HYBRID_TOP_ZOOM = "1.0"
DEFAULT_HYBRID_BOTTOM_ZOOM = "1.0"
DEFAULT_HYBRID_COMPOSITE_PAD = False
DEFAULT_HYBRID_COMPOSITE_PAD_COLOR = "#000000"
DEFAULT_HYBRID_COMPOSITE_PAD_ANCHOR = "center"
DEFAULT_HYBRID_COMPOSITE_OFFSET_X = "0.0"
DEFAULT_HYBRID_COMPOSITE_OFFSET_Y = "0.0"
DEFAULT_HYBRID_COMPOSITE_OFFSET_UNITS = "frac"
DEFAULT_HORIZONTAL_ASPECT = "16:9"
DEFAULT_VERTICAL_ASPECT = "4:5"
HYBRID_ASPECT_PRESETS = [
    ("16:9", "16:9"),
    ("9:16", "9:16"),
    ("4:5", "4:5"),
    ("4:3", "4:3"),
    ("1:1", "1:1"),
    ("2.39:1", "2.39:1"),
    ("Original", "original"),
    ("Adaptive", "adaptive"),
]
HYBRID_ASPECT_PRESET_VALUES = {val for _, val in HYBRID_ASPECT_PRESETS}
DEFAULT_VIDEO_OFFSET_X = "0"
DEFAULT_VIDEO_OFFSET_Y = "0"
DEFAULT_VIDEO_OFFSET_UNITS = "px"
DEFAULT_FRUC = False
DEFAULT_FRUC_FPS = "60"
DEFAULT_BURN_SUBTITLES = True
DEFAULT_RENDER_BY_CHAPTERS = False
DEFAULT_SPLIT_SUBTITLES_BY_CHAPTER = False
DEFAULT_SPLIT_JSON_BY_CHAPTER = True
DEFAULT_CHAPTER_JSON_SUFFIX = "-shorts"
DEFAULT_CHAPTER_METADATA_JSON_PATH = ""
DEFAULT_USE_SHARPENING = True
DEFAULT_FFMPEG_DENOISE_VULKAN = False
DEFAULT_ADD_BLANK_END = False
DEFAULT_BLANK_END_DURATION = "20"

DEFAULT_CHROMA_SUBSAMPLING = "420"
DEFAULT_COLOR_PRESET_SDR = "bt709"
DEFAULT_COLOR_PRESET_HDR = "bt2020_pq"
DEFAULT_HDR_MASTER_DISPLAY = "G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1)"
DEFAULT_HDR_MAX_CLL = "1000,400"

CHROMA_DISPLAY_MAP = {"420": "4:2:0", "422": "4:2:2", "444": "4:4:4"}
CHROMA_VALUE_MAP = {v: k for k, v in CHROMA_DISPLAY_MAP.items()}
CHROMA_LABELS = list(CHROMA_DISPLAY_MAP.values())


def _normalize_chroma_code(value):
    if value is None:
        return "420"
    s = str(value).strip()
    if s in CHROMA_DISPLAY_MAP:
        return s
    if s in CHROMA_VALUE_MAP:
        return CHROMA_VALUE_MAP[s]
    loose = s.replace(":", "").replace(" ", "")
    if loose in CHROMA_DISPLAY_MAP:
        return loose
    return "420"


def _normalize_cuda_interp_algo(algo):
    algo_str = str(algo).lower() if algo else "lanczos"
    if algo_str in ("nearest", "bilinear", "bicubic", "lanczos"):
        return algo_str
    return "lanczos"


COLOR_PRESET_LOOKUP = {
    "bt709": {"mode": "sdr", "label": "BT.709 (Standard SDR)",
              "primaries": "bt709", "trc": "bt709", "matrix": "bt709", "range": "tv",
              "range_ffmpeg": "tv", "svt_prim": 1, "svt_trc": 1, "svt_matrix": 1},
    "bt601_ntsc": {"mode": "sdr", "label": "BT.601 NTSC (Legacy SD)",
                   "primaries": "smpte170m", "trc": "smpte170m", "matrix": "smpte170m", "range": "tv",
                   "range_ffmpeg": "tv", "svt_prim": 6, "svt_trc": 6, "svt_matrix": 6},
    "bt601_pal": {"mode": "sdr", "label": "BT.601 PAL (Legacy SD)",
                  "primaries": "bt470bg", "trc": "bt470bg", "matrix": "bt470bg", "range": "tv",
                  "range_ffmpeg": "tv", "svt_prim": 5, "svt_trc": 5, "svt_matrix": 5},
    "srgb": {"mode": "sdr", "label": "sRGB (Web / Gaming)",
             "primaries": "bt709", "trc": "iec61966-2-1", "matrix": "bt709", "range": "pc",
             "range_ffmpeg": "pc", "svt_prim": 1, "svt_trc": 13, "svt_matrix": 1},
    "bt2020_sdr": {"mode": "sdr", "label": "BT.2020 SDR (Advanced)",
                   "primaries": "bt2020", "trc": "bt2020-10", "matrix": "bt2020nc", "range": "tv",
                   "range_ffmpeg": "tv", "svt_prim": 9, "svt_trc": 14, "svt_matrix": 9},
    "bt2020_pq": {"mode": "hdr", "label": "BT.2020 PQ (HDR10)",
                  "primaries": "bt2020", "trc": "smpte2084", "matrix": "bt2020nc", "range": "tv",
                  "range_ffmpeg": "tv", "svt_prim": 9, "svt_trc": 16, "svt_matrix": 9},
    "bt2020_hlg": {"mode": "hdr", "label": "BT.2020 HLG (Broadcast)",
                   "primaries": "bt2020", "trc": "arib-std-b67", "matrix": "bt2020nc", "range": "tv",
                   "range_ffmpeg": "tv", "svt_prim": 9, "svt_trc": 18, "svt_matrix": 9},
    "dolby_vision_pq": {"mode": "dv",
                        "label": "Dolby Vision Profile 8.1 (HEVC Main 10, PQ)",
                        "primaries": "bt2020", "trc": "smpte2084", "matrix": "bt2020nc",
                        "range": "tv", "range_ffmpeg": "tv",
                        "svt_prim": 9, "svt_trc": 16, "svt_matrix": 9,
                        "dv_profile": "8.1", "cm_source_format": "pq bt2020"},
    "dolby_vision_hlg": {"mode": "dv",
                         "label": "Dolby Vision Profile 8.4 (HEVC Main 10, HLG)",
                         "primaries": "bt2020", "trc": "arib-std-b67", "matrix": "bt2020nc",
                         "range": "tv", "range_ffmpeg": "tv",
                         "svt_prim": 9, "svt_trc": 18, "svt_matrix": 9,
                         "dv_profile": "8.4", "cm_source_format": "hlg bt2020"},
    "dolby_vision_auto": {"mode": "dv",
                          "label": "Dolby Vision (auto-match source)",
                          "primaries": "bt2020", "trc": "smpte2084", "matrix": "bt2020nc",
                          "range": "tv", "range_ffmpeg": "tv",
                          "svt_prim": 9, "svt_trc": 16, "svt_matrix": 9,
                          "dv_profile": "8.1", "cm_source_format": "pq bt2020",
                          "auto": True},
}

DEFAULT_NVENC_PRESET = "p1"
DEFAULT_NVENC_TUNE = "hq"
DEFAULT_NVENC_PROFILE_SDR = "high"
DEFAULT_NVENC_PROFILE_HDR = "main10"
DEFAULT_NVENC_RC_LOOKAHEAD = "32"
DEFAULT_NVENC_MULTIPASS = "fullres"
DEFAULT_NVENC_SPATIAL_AQ = "1"
DEFAULT_NVENC_TEMPORAL_AQ = "1"
DEFAULT_NVENC_BFRAMES = "4"
DEFAULT_NVENC_B_REF_MODE = "middle"
DEFAULT_NVENC_INTERMEDIATE_ALL_I = True
DEFAULT_NVENCC_DECODE_MODE = "auto"
DEFAULT_NVENCC_COLOR_TAG_MODE = "auto"
DEFAULT_NVENCC_COLOR_PRIM = "bt709"
DEFAULT_NVENCC_COLOR_TRANSFER = "bt709"
DEFAULT_NVENCC_COLOR_MATRIX = "bt709"
DEFAULT_NVENCC_OUTPUT_DEPTH = "auto"
DEFAULT_NVENCC_STRICT_NO_COLOR_TAGGING = False
DEFAULT_NVENCC_SUBBURN_SHAPING = "complex"
DEFAULT_NVENCC_SUBBURN_BRIGHTNESS = "0.0"
DEFAULT_NVENCC_SUBBURN_CONTRAST = "1.0"
DEFAULT_NVENCC_SUBBURN_TRANSPARENCY = "0.0"
DEFAULT_NVENCC_SUBBURN_TS_OFFSET = "0.0"
DEFAULT_FFMPEG_THREADS = "0"
DEFAULT_FFMPEG_PRIORITY = "normal"
DEFAULT_SHARPENING_ALGO = "unsharp"
DEFAULT_SHARPENING_STRENGTH = "0.5"

DEFAULT_ENCODER_FAMILY = "nvenc"
DEFAULT_CPU_X264_PRESET = "medium"
DEFAULT_CPU_X265_PRESET = "medium"
DEFAULT_CPU_SVTAV1_PRESET = "7"
DEFAULT_CPU_CRF = "0"

SUBFOLDER_MODE_DISPLAY_MAP = {
    "none": "None (Default: Output)",
    "resolution": "Resolution (e.g., 1080p)",
    "format_layout": "Format & Layout (e.g., 1080p_SDR_Vertical_9x16)",
    "preset": "Preset Name",
    "video": "Video Name"
}
SUBFOLDER_MODE_VALUE_MAP = {v: k for k, v in SUBFOLDER_MODE_DISPLAY_MAP.items()}
SUBFOLDER_MODE_LABELS = list(SUBFOLDER_MODE_DISPLAY_MAP.values())

DEFAULT_SUBFOLDER_MODE = "none"
DEFAULT_OUTPUT_TO_SUBFOLDERS = False
DEFAULT_SUBFOLDER_BY_SUBTITLE = False
DEFAULT_GROUP_BY_PRESET = False
DEFAULT_GROUP_BY_VIDEO = False
DEFAULT_GROUP_BY_RESOLUTION = False
DEFAULT_GROUP_BY_DR = True
DEFAULT_GROUP_BY_LANGUAGE = True
DEFAULT_SUBFOLDER_OVERRIDE = ""
DEFAULT_SINGLE_OUTPUT_DIR_NAME = "Output"

DEFAULT_NORMALIZE_AUDIO = False
DEFAULT_USE_DYNAUDNORM = True
DEFAULT_LOUDNESS_TARGET = "-13"
DEFAULT_LOUDNESS_RANGE = "7"
DEFAULT_TRUE_PEAK = "-1.0"
DEFAULT_DYNAUDNORM_FRAME_LEN = "100"
DEFAULT_DYNAUDNORM_GAUSS_WIN = "3"
DEFAULT_DYNAUDNORM_PEAK = "1.0"
DEFAULT_DYNAUDNORM_MAX_GAIN = "100.0"
DEFAULT_USE_LOUDNESS_WAR = True
DEFAULT_COMPRESSOR_THRESHOLD = "-60"
DEFAULT_COMPRESSOR_RATIO = "3"
DEFAULT_COMPRESSOR_ATTACK = "0.7"
DEFAULT_COMPRESSOR_RELEASE = "50"
DEFAULT_COMPRESSOR_MAKEUP = "12"
DEFAULT_LIMITER_LIMIT = "0"
DEFAULT_MEASURE_LOUDNESS = False
DEFAULT_AUDIO_MONO = False
DEFAULT_AUDIO_STEREO_DOWNMIX = False
DEFAULT_AUDIO_STEREO_SOFALIZER = False
DEFAULT_AUDIO_SURROUND_51 = False
DEFAULT_AUDIO_PASSTHROUGH = True

# === v8.25: per-track loudness scope ===
DEFAULT_LOUDNESS_APPLY_MONO = True
DEFAULT_LOUDNESS_APPLY_STEREO = True
DEFAULT_LOUDNESS_APPLY_SURROUND_51 = True
DEFAULT_LOUDNESS_APPLY_ECLIPSA = True

DEFAULT_SUBTITLE_FONT = "Futura"
DEFAULT_LANGUAGE_FONT_OVERRIDES = {
    "-zh": "FZCuSong-B09S",
    "-cn": "FZCuSong-B09S",
    "-tw": "FOT-Matisse Pro DB",
    "-jp": "FOT-Matisse Pro DB",
    "-ko": "FOT-Matisse Pro DB"
}
DEFAULT_SUBTITLE_FONT_SIZE = "32"
DEFAULT_SUBTITLE_ALIGNMENT = "bottom"
DEFAULT_SUBTITLE_PIPELINE = "gpu_cuda"
DEFAULT_SUBTITLE_CHECK_FONT_COMPATIBILITY = True
DEFAULT_SUBTITLE_BOLD = True
DEFAULT_SUBTITLE_ITALIC = False
DEFAULT_SUBTITLE_UNDERLINE = False
DEFAULT_SUBTITLE_MARGIN_V = "335"
DEFAULT_SUBTITLE_MARGIN_L = "50"
DEFAULT_SUBTITLE_MARGIN_R = "100"
DEFAULT_SUBTITLE_SEAM_H_OFFSET = "0"
DEFAULT_SUBTITLE_SEAM_V_OFFSET = "0"
DEFAULT_SUBTITLE_SPACING = "0"
DEFAULT_SUBTITLE_LINE_SPACING = "0"
DEFAULT_REFORMAT_SUBTITLES = True
DEFAULT_WRAP_LIMIT = "42"
DEFAULT_SUBTITLE_MAX_LINES = "0"
DEFAULT_MULTILINE_WRAP = False
DEFAULT_SUBTITLE_REPEAT_MIN_RUN = "12"
DEFAULT_SUBTITLE_REPEAT_RATIO = "0.75"

DEFAULT_FILL_COLOR = "#FFAA00"
DEFAULT_FILL_ALPHA = 0
DEFAULT_OUTLINE_COLOR = "#000000"
DEFAULT_OUTLINE_ALPHA = 0
DEFAULT_OUTLINE_WIDTH = "9"
DEFAULT_SHADOW_COLOR = "#202020"
DEFAULT_SHADOW_ALPHA = 120
DEFAULT_SHADOW_OFFSET_X = "2"
DEFAULT_SHADOW_OFFSET_Y = "4"
DEFAULT_SHADOW_BLUR = "2"
# Blur only the shadow (separate ASS layer) instead of softening the outline too.
DEFAULT_SHADOW_BLUR_ONLY = True
DEFAULT_SHADOW_SPREAD = "0"
DEFAULT_SHADOW_BLUR_MODE = "gaussian"
DEFAULT_SUBTITLE_BORDER_STYLE = "1"

DEFAULT_SUBTITLE_BG_ENABLED = False
DEFAULT_SUBTITLE_BG_MODE = "pill"
DEFAULT_SUBTITLE_BG_COLOR = "#000000"
DEFAULT_SUBTITLE_BG_ALPHA = 0
DEFAULT_SUBTITLE_BG_RADIUS = "16"
DEFAULT_SUBTITLE_BG_PAD_X = "20"
DEFAULT_SUBTITLE_BG_PAD_Y = "10"

DEFAULT_TITLE_BURN_ENABLED = False
DEFAULT_TITLE_JSON_SUFFIX = ""
DEFAULT_TITLE_REMOVE_HASHTAGS = True
DEFAULT_TITLE_ENABLE_EMOJI = True
DEFAULT_TITLE_AUTODETECT = True
DEFAULT_TITLE_OVERRIDE_TEXT = ""
DEFAULT_TITLE_FALLBACK_TEXT = ""
# v8.65: Per-job title provenance, stored in job options under "_title_source"
# and never persisted into presets. "manual" titles beat JSON auto-detection.
TITLE_SOURCE_DETECTED = "detected"
TITLE_SOURCE_MANUAL = "manual"
# v8.65: Option keys that belong to an individual job, not to a preset.
PER_JOB_TITLE_KEYS = ("title_override_text", "_title_source")
DEFAULT_TITLE_START_TIME = "00:00:00.00"
DEFAULT_TITLE_END_TIME = "00:00:03.00"
DEFAULT_TITLE_FONT = "Futura"
DEFAULT_TITLE_FONT_SIZE = "48"
DEFAULT_TITLE_BOLD = True
DEFAULT_TITLE_ITALIC = False
DEFAULT_TITLE_UNDERLINE = False
DEFAULT_TITLE_ALIGNMENT = "top"
DEFAULT_TITLE_SEAM_H_OFFSET = "0"
DEFAULT_TITLE_SEAM_V_OFFSET = "0"
DEFAULT_TITLE_MARGIN_V = "50"
DEFAULT_TITLE_MARGIN_L = "50"
DEFAULT_TITLE_MARGIN_R = "50"
DEFAULT_TITLE_REFORMAT = False
DEFAULT_TITLE_MAX_LINES = "0"
DEFAULT_TITLE_PRESERVE_LINE_BREAKS = True
DEFAULT_TITLE_PIPELINE = "gpu_cuda"
DEFAULT_TITLE_CHECK_FONT_COMPATIBILITY = False
DEFAULT_TITLE_LANGUAGE_FONT_OVERRIDES = {
    "-zh": "FZCuSong-B09S",
    "-cn": "FZCuSong-B09S",
    "-tw": "FOT-Matisse Pro DB",
    "-jp": "FOT-Matisse Pro DB",
    "-ko": "FOT-Matisse Pro DB"
}
DEFAULT_TITLE_FILL_COLOR = "#FFFFFF"
DEFAULT_TITLE_FILL_ALPHA = 0
DEFAULT_TITLE_OUTLINE_COLOR = "#000000"
DEFAULT_TITLE_OUTLINE_ALPHA = 0
DEFAULT_TITLE_OUTLINE_WIDTH = "3"
DEFAULT_TITLE_SHADOW_COLOR = "#000000"
DEFAULT_TITLE_SHADOW_ALPHA = 128
DEFAULT_TITLE_SHADOW_OFFSET_X = "2"
DEFAULT_TITLE_SHADOW_OFFSET_Y = "3"
DEFAULT_TITLE_SHADOW_BLUR = "4"
DEFAULT_TITLE_SHADOW_BLUR_ONLY = True
DEFAULT_TITLE_SHADOW_SPREAD = "0"
DEFAULT_TITLE_SHADOW_BLUR_MODE = "gaussian"
DEFAULT_TITLE_BORDER_STYLE = "1"
DEFAULT_TITLE_SPACING = "0"
DEFAULT_TITLE_LINE_SPACING = "0"
DEFAULT_TITLE_WRAP_LIMIT = "0"

DEFAULT_TITLE_BG_ENABLED = False
DEFAULT_TITLE_BG_MODE = "pill"
DEFAULT_TITLE_BG_COLOR = "#000000"
DEFAULT_TITLE_BG_ALPHA = 0
DEFAULT_TITLE_BG_RADIUS = "16"
DEFAULT_TITLE_BG_PAD_X = "20"
DEFAULT_TITLE_BG_PAD_Y = "10"

DEBUG_MODE = False

CURRENT_FFMPEG_PROCESS = None
CURRENT_TEMP_FILE = None
CURRENT_JOB_TEMP_DIR = None
CURRENT_BATCH_TRACKER = None
TRACKED_TEMP_FILES = set()
TRACKED_TEMP_LOCK = threading.Lock()


def debug_print(*args, **kwargs):
    if DEBUG_MODE:
        print("[DEBUG]", *args, **kwargs)


env = os.environ.copy()
env["PYTHONIOENCODING"] = "utf-8"

FFMPEG_PRIORITY_LABELS = ["idle", "below_normal", "normal", "above_normal", "high", "realtime"]


class VideoProcessingError(Exception):
    pass


def normalize_ffmpeg_threads(value):
    try:
        n = int(str(value).strip())
        return n if n >= 0 else 0
    except Exception:
        return 0


def normalize_ffmpeg_priority(value):
    raw = str(value).strip().lower()
    return raw if raw in FFMPEG_PRIORITY_LABELS else DEFAULT_FFMPEG_PRIORITY


def get_windows_creationflags_for_priority(priority_label):
    if os.name != "nt":
        return 0
    priority_map = {
        "idle": getattr(subprocess, "IDLE_PRIORITY_CLASS", 0),
        "below_normal": getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
        "normal": getattr(subprocess, "NORMAL_PRIORITY_CLASS", 0),
        "above_normal": getattr(subprocess, "ABOVE_NORMAL_PRIORITY_CLASS", 0),
        "high": getattr(subprocess, "HIGH_PRIORITY_CLASS", 0),
        "realtime": getattr(subprocess, "REALTIME_PRIORITY_CLASS", 0),
    }
    return priority_map.get(normalize_ffmpeg_priority(priority_label), 0)


def _normalize_temp_path(path):
    if not path:
        return ""
    if not os.path.isabs(path):
        path = os.path.join(os.getcwd(), path)
    return os.path.abspath(path)


def register_temp_file(path):
    norm = _normalize_temp_path(path)
    if not norm:
        return
    with TRACKED_TEMP_LOCK:
        TRACKED_TEMP_FILES.add(norm)


def unregister_temp_file(path):
    norm = _normalize_temp_path(path)
    if not norm:
        return
    with TRACKED_TEMP_LOCK:
        TRACKED_TEMP_FILES.discard(norm)


def cleanup_tracked_temp_files(verbose=False):
    with TRACKED_TEMP_LOCK:
        tracked = list(TRACKED_TEMP_FILES)
        TRACKED_TEMP_FILES.clear()
    for temp_path in tracked:
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
                if verbose:
                    print(f"[INFO] Cleaned up temp file: {temp_path}")
        except Exception as e:
            if verbose:
                print(f"[WARN] Could not delete temp file: {temp_path} ({e})")


def cleanup_single_temp_file(path, verbose=False):
    norm = _normalize_temp_path(path)
    if not norm:
        return
    try:
        if os.path.exists(norm):
            os.remove(norm)
            if verbose:
                print(f"[INFO] Cleaned up temp file: {norm}")
    except Exception as e:
        if verbose:
            print(f"[WARN] Could not delete temp file: {norm} ({e})")
    finally:
        unregister_temp_file(norm)


def get_temp_work_dir():
    if CURRENT_JOB_TEMP_DIR and os.path.isdir(CURRENT_JOB_TEMP_DIR):
        return CURRENT_JOB_TEMP_DIR
    return os.getcwd()


def format_duration(seconds):
    if seconds is None:
        return "N/A"
    try:
        sec = max(0.0, float(seconds))
    except (TypeError, ValueError):
        return "N/A"
    hrs = int(sec // 3600)
    mins = int((sec % 3600) // 60)
    rem_sec = sec % 60
    if hrs > 0:
        return f"{hrs}h {mins:02d}m {rem_sec:04.1f}s"
    elif mins > 0:
        return f"{mins}m {rem_sec:04.1f}s"
    else:
        return f"{rem_sec:.2f}s"


def format_file_size(size_bytes):
    if size_bytes is None:
        return "Unknown"
    try:
        val = float(size_bytes)
        if val < 0:
            return "Unknown"
    except (TypeError, ValueError):
        return "Unknown"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if val < 1024.0:
            return f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} PB"


class BatchTracker:
    def __init__(self, jobs):
        self.jobs = list(jobs or [])
        self.total_jobs = len(self.jobs)
        self.start_wall = None
        self.start_mono = None
        self.end_wall = None
        self.end_mono = None
        self.is_active = False
        self.is_interrupted = False
        self.is_printed = False
        self.active_job_index = None
        self.active_job_start_mono = None
        self.records = []
        for i, j in enumerate(self.jobs):
            src_path = j.get('video_path', '')
            src_size = None
            if src_path and os.path.exists(src_path):
                try:
                    src_size = os.path.getsize(src_path)
                except Exception:
                    pass
            self.records.append({
                'index': i + 1,
                'display_name': j.get('display_name', f"Job {i+1}"),
                'video_path': src_path,
                'source_size': src_size,
                'status': 'NOT STARTED',
                'start_mono': None,
                'end_mono': None,
                'duration': None,
                'output_file': None,
                'output_size': None,
                'resolution': j.get('options', {}).get('resolution', 'Unknown'),
                'orientation': j.get('options', {}).get('orientation', 'Unknown'),
                'codec': j.get('options', {}).get('video_codec', 'Unknown'),
                'backend': j.get('options', {}).get('encoder_backend', 'Unknown'),
                'error': None,
            })

    def start(self):
        from datetime import datetime
        self.start_wall = datetime.now()
        self.start_mono = time.time()
        self.is_active = True
        global CURRENT_BATCH_TRACKER
        CURRENT_BATCH_TRACKER = self
        return self

    def job_started(self, index, job=None):
        self.active_job_index = index
        self.active_job_start_mono = time.time()
        if 0 <= index < len(self.records):
            rec = self.records[index]
            rec['status'] = 'IN PROGRESS'
            rec['start_mono'] = self.active_job_start_mono
            if job:
                rec['resolution'] = job.get('options', {}).get('resolution', rec['resolution'])
                rec['codec'] = job.get('options', {}).get('video_codec', rec['codec'])
                rec['backend'] = job.get('options', {}).get('encoder_backend', rec['backend'])

    def job_succeeded(self, index, job=None, output_file=None, orientation=None):
        now = time.time()
        if 0 <= index < len(self.records):
            rec = self.records[index]
            rec['status'] = 'SUCCESS'
            rec['end_mono'] = now
            start_m = rec['start_mono'] or self.active_job_start_mono or now
            rec['duration'] = max(0.0, now - start_m)
            rec['output_file'] = output_file
            if orientation:
                rec['orientation'] = orientation
            if output_file and os.path.exists(output_file):
                try:
                    rec['output_size'] = os.path.getsize(output_file)
                except Exception:
                    pass
        if self.active_job_index == index:
            self.active_job_index = None
            self.active_job_start_mono = None

    def job_failed(self, index, job=None, error_msg=None, orientation=None):
        now = time.time()
        if 0 <= index < len(self.records):
            rec = self.records[index]
            rec['status'] = 'FAILED'
            rec['end_mono'] = now
            start_m = rec['start_mono'] or self.active_job_start_mono or now
            rec['duration'] = max(0.0, now - start_m)
            rec['error'] = str(error_msg or "")
            if orientation:
                rec['orientation'] = orientation
        if self.active_job_index == index:
            self.active_job_index = None
            self.active_job_start_mono = None

    def interrupt(self):
        from datetime import datetime
        now = time.time()
        if not self.end_wall:
            self.end_wall = datetime.now()
            self.end_mono = now
        self.is_active = False
        self.is_interrupted = True
        if self.active_job_index is not None and 0 <= self.active_job_index < len(self.records):
            rec = self.records[self.active_job_index]
            rec['status'] = 'INTERRUPTED'
            rec['end_mono'] = now
            start_m = rec['start_mono'] or self.active_job_start_mono or now
            rec['duration'] = max(0.0, now - start_m)
        for i, rec in enumerate(self.records):
            if rec['status'] in ('NOT STARTED', 'IN PROGRESS') and i != self.active_job_index:
                rec['status'] = 'CANCELLED'

    def finish(self):
        from datetime import datetime
        if not self.end_mono:
            self.end_wall = datetime.now()
            self.end_mono = time.time()
        self.is_active = False

    def get_total_duration(self):
        start = self.start_mono or time.time()
        end = self.end_mono or time.time()
        return max(0.0, end - start)

    def get_total_duration_str(self):
        return format_duration(self.get_total_duration())

    def get_last_job_duration_str(self):
        for rec in reversed(self.records):
            if rec.get('duration') is not None:
                return format_duration(rec['duration'])
        return "N/A"

    def generate_summary_text(self):
        total_dur = self.get_total_duration()
        tot_str = format_duration(total_dur)
        start_str = self.start_wall.strftime("%Y-%m-%d %H:%M:%S") if self.start_wall else "N/A"
        end_str = self.end_wall.strftime("%Y-%m-%d %H:%M:%S") if self.end_wall else "N/A"

        successful = sum(1 for r in self.records if r['status'] == 'SUCCESS')
        failed = sum(1 for r in self.records if r['status'] == 'FAILED')
        interrupted = sum(1 for r in self.records if r['status'] == 'INTERRUPTED')
        skipped = sum(1 for r in self.records if r['status'] in ('CANCELLED', 'NOT STARTED'))

        status_line = "INTERRUPTED (Ctrl+C)" if self.is_interrupted else "COMPLETED"
        if failed > 0 and not self.is_interrupted:
            status_line = "COMPLETED WITH ERRORS"

        lines = [
            "\n" + "=" * 80,
            f"{'BATCH PROCESSING SUMMARY':^80}",
            "=" * 80,
            f"Batch Started:   {start_str}",
            f"Batch Ended:     {end_str}",
            f"Total Duration:  {tot_str} ({total_dur:.2f}s)",
            f"Batch Status:    {status_line}",
            f"Queue Progress:  {successful + failed + interrupted}/{self.total_jobs} processed "
            f"({successful} succeeded, {failed} failed, {interrupted} interrupted, {skipped} skipped)",
            "-" * 80,
        ]

        for r in self.records:
            idx = r['index']
            st = r['status']
            dur_str = format_duration(r['duration']) if r['duration'] is not None else "N/A"
            lines.append(f"[{idx}/{self.total_jobs}] {st} - {dur_str}")

            src_name = os.path.basename(r['video_path']) if r['video_path'] else r['display_name']
            src_sz = f" ({format_file_size(r['source_size'])})" if r['source_size'] is not None else ""
            lines.append(f"      Input:   {src_name}{src_sz}")

            if st == 'SUCCESS' and r['output_file']:
                out_sz = f" ({format_file_size(r['output_size'])})" if r['output_size'] is not None else ""
                lines.append(f"      Output:  {r['output_file']}{out_sz}")

            lines.append(f"      Config:  {r['resolution']} | {r['orientation']} | {r['backend']} ({r['codec']})")

            if st == 'FAILED' and r['error']:
                first_line_err = r['error'].strip().splitlines()[0] if r['error'] else "Unknown error"
                lines.append(f"      Error:   {first_line_err[:120]}")
            elif st == 'INTERRUPTED':
                lines.append(f"      Note:    Processing interrupted by user (Ctrl+C)")
            lines.append("")

        if lines and lines[-1] == "":
            lines.pop()
        lines.append("-" * 80)
        lines.append(f"Total Processing Time: {tot_str}")
        lines.append("=" * 80 + "\n")
        return "\n".join(lines)

    def print_summary(self):
        if self.is_printed:
            return
        self.is_printed = True
        print(self.generate_summary_text(), flush=True)


def handle_sigint(signum, frame):
    print("\n\n" + "!" * 60)
    print("[WARN] Ctrl+C detected! Stopping immediately...")
    print("!" * 60)
    global CURRENT_FFMPEG_PROCESS, CURRENT_TEMP_FILE, CURRENT_BATCH_TRACKER
    if CURRENT_FFMPEG_PROCESS:
        try:
            print(f"[INFO] Terminating FFmpeg process (PID: {CURRENT_FFMPEG_PROCESS.pid})...")
            CURRENT_FFMPEG_PROCESS.kill()
            CURRENT_FFMPEG_PROCESS.wait()
        except Exception as e:
            print(f"[ERROR] Failed to kill process: {e}")
    if CURRENT_TEMP_FILE:
        cleanup_single_temp_file(CURRENT_TEMP_FILE, verbose=True)
    cleanup_tracked_temp_files(verbose=True)
    if CURRENT_BATCH_TRACKER and CURRENT_BATCH_TRACKER.is_active:
        CURRENT_BATCH_TRACKER.interrupt()
        CURRENT_BATCH_TRACKER.print_summary()
    print("[INFO] Exiting.")
    sys.exit(0)


def check_cuda_availability():
    try:
        cmd = [FFMPEG_CMD, "-hwaccels"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return "cuda" in result.stdout.lower()
    except Exception as e:
        print(f"[ERROR] Failed to check CUDA availability: {e}")
        return False


def check_ffmpeg_capabilities():
    capabilities = {'cuda': False, 'nvenc': False, 'filters': False, 'cpu_codecs': {}, 'iamf': False}
    try:
        result = subprocess.run([FFMPEG_CMD, "-hwaccels"], capture_output=True, text=True)
        capabilities['cuda'] = "cuda" in result.stdout.lower()
        result = subprocess.run([FFMPEG_CMD, "-encoders"], capture_output=True, text=True)
        stdout_lower = result.stdout.lower()
        capabilities['nvenc'] = any(x in stdout_lower for x in ['h264_nvenc', 'hevc_nvenc', 'av1_nvenc'])
        capabilities['cpu_codecs'] = {
            'libx264': 'libx264' in stdout_lower,
            'libx265': 'libx265' in stdout_lower,
            'libsvtav1': 'libsvtav1' in stdout_lower,
        }
        result = subprocess.run([FFMPEG_CMD, "-filters"], capture_output=True, text=True)
        capabilities['filters'] = all(x in result.stdout.lower() for x in
                                      ['loudnorm', 'dynaudnorm', 'scale_cuda', 'lut3d'])
        result = subprocess.run([FFMPEG_CMD, "-muxers"], capture_output=True, text=True)
        mux_stdout = (result.stdout or "").lower()
        capabilities['iamf'] = (" iamf" in mux_stdout) or ("\niamf" in mux_stdout)
        return capabilities
    except Exception as e:
        print(f"[ERROR] Failed to check FFmpeg capabilities: {e}")
        return capabilities


def check_nvencc_availability():
    if os.path.isfile(NVENCC_CMD):
        return True
    return shutil.which(NVENCC_CMD) is not None


def check_dolby_tools():
    cm = shutil.which(CM_ANALYZE_CMD) is not None or os.path.isfile(CM_ANALYZE_CMD)
    dv = shutil.which(DOVI_TOOL_CMD) is not None or os.path.isfile(DOVI_TOOL_CMD)
    return cm, dv


def list_dolby_mastering_displays():
    try:
        r = subprocess.run([CM_ANALYZE_CMD, "--show-mastering-displays"],
                           capture_output=True, text=True, timeout=15)
        out = (r.stdout or "") + (r.stderr or "")
        entries = []
        for line in out.splitlines():
            m = re.match(r'\s*(\d+):\s*(.+?)\s*$', line)
            if m:
                entries.append((m.group(1), m.group(2).strip()))
        return entries
    except Exception:
        return []


def check_decoder_availability(codec_name):
    try:
        cmd = [FFMPEG_CMD, "-decoders"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        decoder_name = f"{codec_name}_cuvid"
        if decoder_name in result.stdout:
            return True, f"CUDA decoder available: {decoder_name}"
        elif codec_name in result.stdout:
            return True, f"Software decoder available: {codec_name}"
        else:
            return False, f"No decoder found for: {codec_name}"
    except Exception as e:
        return False, f"Error checking decoders: {e}"


def safe_ffprobe(cmd, operation="operation"):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30, env=env)
        return result
    except subprocess.TimeoutExpired:
        raise VideoProcessingError(f"FFprobe {operation} timed out after 30 seconds")
    except subprocess.CalledProcessError as e:
        raise VideoProcessingError(f"FFprobe {operation} failed: {e.stderr}")
    except FileNotFoundError:
        raise VideoProcessingError("FFprobe not found. Please ensure FFmpeg is installed and in PATH")
    except Exception as e:
        raise VideoProcessingError(f"Unexpected error during {operation}: {e}")


def get_safe_filter_path(path, base_dir=None):
    if not path:
        return ""
    target_path = str(path)
    if base_dir:
        try:
            rel = os.path.relpath(target_path, base_dir)
            if not rel.startswith(".."):
                target_path = rel
        except ValueError:
            pass
    return target_path.replace('\\', '/')


def escape_ffmpeg_filter_path(path, base_dir=None):
    if not path:
        return ""
    p = get_safe_filter_path(path, base_dir)
    p = p.replace(':', '\\\\:').replace(' ', '\\\\ ').replace(',', '\\\\,')
    p = p.replace("'", r"\\\'").replace('[', '\\\\[').replace(']', '\\\\]')
    return p


def get_file_duration(file_path):
    cmd = [FFPROBE_CMD, "-v", "error", "-show_entries", "format=duration",
           "-of", "default=noprint_wrappers=1:nokey=1", file_path]
    try:
        result = safe_ffprobe(cmd, "duration check")
        return float(result.stdout.strip())
    except Exception:
        return 0.0


def safe_ffmpeg_execution(cmd, operation="encoding", duration=None, progress_callback=None,
                          priority="normal", cwd=None):
    global CURRENT_FFMPEG_PROCESS
    try:
        if duration is not None:
            try:
                duration = float(duration)
                if duration <= 0:
                    duration = None
            except (TypeError, ValueError):
                duration = None
        popen_kwargs = {
            "stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
            "stdin": subprocess.DEVNULL, "env": env, "text": True,
            "encoding": "utf-8", "errors": "replace", "bufsize": 1,
        }
        creationflags = get_windows_creationflags_for_priority(priority)
        if creationflags:
            popen_kwargs["creationflags"] = creationflags
        if cwd:
            popen_kwargs["cwd"] = cwd
        process = subprocess.Popen(cmd, **popen_kwargs)
        CURRENT_FFMPEG_PROCESS = process
        recent_lines = deque(maxlen=400)
        time_pattern = re.compile(r'time=(\d{2}):(\d{2}):(\d{2}(?:\.\d+)?)')
        exit_code_pattern = re.compile(r'^Exiting with exit code (-?\d+)\s*$')
        reported_exit_code = None
        carry = ""
        progress_line_active = False
        last_progress_len = 0
        while True:
            if process.stdout is None:
                break
            ch = process.stdout.read(1)
            if ch == "":
                if process.poll() is not None:
                    if carry.strip():
                        line = carry.strip()
                        recent_lines.append(line)
                        sys.stdout.write(("\n" if progress_line_active else "") + line + "\n")
                        sys.stdout.flush()
                        exit_match = exit_code_pattern.match(line)
                        if exit_match:
                            reported_exit_code = int(exit_match.group(1))
                    break
                continue
            if ch in ("\r", "\n"):
                line = carry.strip()
                carry = ""
                if not line:
                    continue
                recent_lines.append(line)
                if duration and progress_callback and "time=" in line:
                    match = time_pattern.search(line)
                    if match:
                        h, m, s = match.groups()
                        current_seconds = int(h) * 3600 + int(m) * 60 + float(s)
                        percent = min(100, (current_seconds / duration) * 100)
                        progress_callback(percent)
                is_progress_like = any(tok in line for tok in
                                       ("frame=", "fps=", "time=", "speed=", "bitrate="))
                if is_progress_like:
                    pad = " " * max(0, last_progress_len - len(line))
                    sys.stdout.write("\r" + line + pad)
                    sys.stdout.flush()
                    progress_line_active = True
                    last_progress_len = len(line)
                else:
                    if progress_line_active:
                        sys.stdout.write("\n")
                        progress_line_active = False
                        last_progress_len = 0
                    sys.stdout.write(line + "\n")
                    sys.stdout.flush()
                exit_match = exit_code_pattern.match(line)
                if exit_match:
                    reported_exit_code = int(exit_match.group(1))
                    break
            else:
                carry += ch
        try:
            return_code = process.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            print(
                f"[WARN] FFmpeg hung during process teardown after reporting exit code "
                f"{reported_exit_code}; terminating zombie process."
            )
            try:
                process.kill()
            except Exception:
                pass
            try:
                process.wait(timeout=2.0)
            except Exception:
                pass
            return_code = reported_exit_code if reported_exit_code is not None else -1
        if reported_exit_code is not None and return_code != reported_exit_code:
            return_code = reported_exit_code
        if process.stdout is not None:
            try:
                process.stdout.close()
            except Exception:
                pass
        CURRENT_FFMPEG_PROCESS = None
        if progress_line_active:
            sys.stdout.write("\n")
        if return_code != 0:
            error_tail = "\n".join(recent_lines)
            raise VideoProcessingError(
                f"FFmpeg {operation} failed with return code {return_code}\n"
                f"--- Last FFmpeg output ---\n{error_tail}"
            )
        return return_code
    except VideoProcessingError:
        CURRENT_FFMPEG_PROCESS = None
        raise
    except FileNotFoundError:
        CURRENT_FFMPEG_PROCESS = None
        raise VideoProcessingError("FFmpeg not found. Please ensure FFmpeg is installed and in PATH")
    except Exception as e:
        CURRENT_FFMPEG_PROCESS = None
        raise VideoProcessingError(f"Unexpected error during {operation}: {e}")


def get_char_width(char):
    w = unicodedata.east_asian_width(char)
    return 2 if w in ('F', 'W', 'A') else 1


def sanitize_title(raw_title, remove_hashtags=True, keep_emoji=True):
    title = raw_title or ""
    if "\\u" in title:
        try:
            title = title.encode("utf-8").decode("unicode_escape")
        except Exception:
            pass
    if remove_hashtags:
        title = re.split(r'\s*#', title)[0]
    if not keep_emoji:
        emoji_pattern = re.compile("["
                                   u"\U0001F600-\U0001F64F"
                                   u"\U0001F300-\U0001F5FF"
                                   u"\U0001F680-\U0001F6FF"
                                   u"\U0001F1E0-\U0001F1FF"
                                   u"\U00002702-\U000027B0"
                                   u"\U000024C2-\U0001F251"
                                   u"\U0001F900-\U0001F9FF"
                                   u"\U0001FA00-\U0001FA6F"
                                   u"\U0001FA70-\U0001FAFF"
                                   u"\U00002600-\U000026FF"
                                   u"\U00002300-\U000023FF"
                                   u"\u200D" u"\uFE0F" "]+", flags=re.UNICODE)
        title = emoji_pattern.sub('', title)
    title = title.translate(str.maketrans({
        "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
        "\u2014": "-", "\u2015": "-", "\u2212": "-", "\u00A0": " ",
        "\u2018": "'", "\u2019": "'", "\u201C": "\"", "\u201D": "\"", "\u2026": "...",
    }))
    title = re.sub(r'\s+', ' ', title)
    return title.strip()


def find_title_json_file(video_path, subtitle_path, json_suffix, remove_hashtags=True, keep_emoji=True):
    if not subtitle_path or subtitle_path.startswith("embedded:"):
        return None, None
    srt_basename = os.path.splitext(subtitle_path)[0]
    candidate_bases = [f"{srt_basename}{json_suffix or ''}"]
    if json_suffix:
        candidate_bases.append(srt_basename)
    seen = set()
    candidate_paths = []
    for base in candidate_bases:
        for ext in (".txt", ".json"):
            path = f"{base}{ext}"
            if path not in seen:
                seen.add(path)
                candidate_paths.append(path)
    for json_path in candidate_paths:
        if not os.path.exists(json_path):
            continue
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            raw_title = data.get('title', '') if isinstance(data, dict) else ''
            if raw_title:
                return json_path, sanitize_title(raw_title, remove_hashtags=remove_hashtags,
                                                 keep_emoji=keep_emoji)
        except Exception as e:
            debug_print(f"Failed to parse JSON title file {json_path}: {e}")
            continue
    return None, None


def find_chapter_metadata_json_file(video_path, subtitle_path=None, explicit_path="",
                                    json_suffix=DEFAULT_CHAPTER_JSON_SUFFIX, top_sibling_path=""):
    """Locate a chapter metadata JSON file via explicit path or companion suffix (default '-shorts')."""
    explicit = (explicit_path or "").strip()
    if explicit and os.path.exists(explicit):
        return explicit
    sfx = (json_suffix or "").strip()
    candidate_bases = []
    for p in (top_sibling_path, video_path):
        if p:
            base = os.path.splitext(p)[0]
            candidate_bases.append(f"{base}{sfx}" if sfx else base)
    if subtitle_path and not str(subtitle_path).startswith("embedded:"):
        sub_base = os.path.splitext(subtitle_path)[0]
        candidate_bases.append(f"{sub_base}{sfx}" if sfx else sub_base)
    seen = set()
    for base in candidate_bases:
        cand = f"{base}.json"
        if cand not in seen:
            seen.add(cand)
            if os.path.exists(cand):
                return cand
    return None


def load_chapter_metadata_json(json_path):
    """Load chapter metadata JSON from disk, returning None on missing or invalid JSON."""
    if not json_path or not os.path.exists(json_path):
        return None
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        debug_print(f"Failed to parse chapter metadata JSON {json_path}: {e}")
        return None


def _normalize_chapter_match_key(text):
    """Normalize a chapter title or entry filename for fuzzy matching."""
    s = (text or "").strip().lower()
    s = os.path.splitext(s)[0]
    s = re.sub(r'\(\s*\d+(?:\.\d+)?s(?:,[^)]*)?\)\s*$', '', s).strip()
    s = re.sub(r'^\d+[_\-\s]+', '', s)
    s = re.sub(r'[^a-z0-9]+', '_', s).strip('_')
    return s


def resolve_chapter_metadata_entry(metadata, chapter_idx, chapter):
    """Match a chapter object against loaded chapter metadata (list, wrapped dict, or keyed dict)."""
    if metadata is None:
        return None
    ch_title = (chapter.get("title") or "").strip() if isinstance(chapter, dict) else ""
    ch_norm = _normalize_chapter_match_key(ch_title)

    items = None
    if isinstance(metadata, list):
        items = metadata
    elif isinstance(metadata, dict):
        for key in ("chapters", "shorts", "segments"):
            if isinstance(metadata.get(key), list):
                items = metadata[key]
                break
        if items is None:
            for k in (ch_title, str(chapter_idx + 1), str(chapter_idx)):
                if k and isinstance(metadata.get(k), dict):
                    return dict(metadata[k])
            for k, v in metadata.items():
                if ch_norm and isinstance(v, dict) and _normalize_chapter_match_key(k) == ch_norm:
                    return dict(v)
            return None

    if not items:
        return None

    # 1. Exact or normalized filename / title match
    if ch_norm:
        for entry in items:
            if not isinstance(entry, dict):
                continue
            for field in ("filename", "chapter_title", "title"):
                val = entry.get(field)
                if val and _normalize_chapter_match_key(str(val)) == ch_norm:
                    return dict(entry)

    # 2. Explicit index or leading NN_ prefix match
    target_1based = chapter_idx + 1
    for entry in items:
        if not isinstance(entry, dict):
            continue
        if entry.get("index") == chapter_idx or entry.get("chapter_index") == target_1based:
            return dict(entry)
        fname = str(entry.get("filename") or "")
        m = re.match(r'^(\d+)[_\-\s]', fname)
        if m and int(m.group(1)) == target_1based:
            return dict(entry)

    # 3. Positional fallback
    if 0 <= chapter_idx < len(items) and isinstance(items[chapter_idx], dict):
        return dict(items[chapter_idx])
    return None


def _parse_test_chapter_indices(spec_str, total_chapters):
    """Parse 1-based chapter spec (e.g. ''/'all' -> all, '2' -> [1], '1, 3, 5-7' -> [0, 2, 4, 5, 6])."""
    if total_chapters <= 0:
        return []
    s = (spec_str or "").strip().lower()
    if not s or s in ("all", "*"):
        return list(range(total_chapters))
    indices = []
    seen = set()
    for part in s.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-", 1)
            try:
                start_1 = int(bounds[0].strip())
                end_1 = int(bounds[1].strip())
                step = 1 if end_1 >= start_1 else -1
                for ch_num in range(start_1, end_1 + step, step):
                    idx = ch_num - 1
                    if 0 <= idx < total_chapters and idx not in seen:
                        seen.add(idx)
                        indices.append(idx)
            except ValueError:
                continue
        else:
            try:
                idx = int(token) - 1
                if 0 <= idx < total_chapters and idx not in seen:
                    seen.add(idx)
                    indices.append(idx)
            except ValueError:
                continue
    return indices if indices else [0]


def smart_wrap_text(text, limit):
    if not text:
        return []
    tokens = []
    current_token = ""
    prohibited_starts = set("!%),.:;?]}¢°'\"†‡℃、。〉》」』】〕〗〙〛！），．：；？］｝")
    for char in text:
        cw = get_char_width(char)
        is_cjk = cw == 2
        is_space = char == ' '
        if is_space:
            if current_token:
                tokens.append({'text': current_token,
                               'width': sum(get_char_width(c) for c in current_token), 'type': 'word'})
                current_token = ""
            tokens.append({'text': ' ', 'width': 1, 'type': 'space'})
        elif is_cjk:
            if current_token:
                tokens.append({'text': current_token,
                               'width': sum(get_char_width(c) for c in current_token), 'type': 'word'})
                current_token = ""
            tokens.append({'text': char, 'width': 2, 'type': 'cjk'})
        else:
            current_token += char
    if current_token:
        tokens.append({'text': current_token,
                       'width': sum(get_char_width(c) for c in current_token), 'type': 'word'})

    lines = []
    current_line_tokens = []
    current_line_width = 0
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if current_line_width + token['width'] <= limit:
            current_line_tokens.append(token)
            current_line_width += token['width']
            i += 1
            continue
        if current_line_width == 0 and token['width'] > limit and token['type'] != 'space':
            chunk = ""
            chunk_w = 0
            for ch in token['text']:
                w = get_char_width(ch)
                if chunk_w + w > limit and chunk:
                    lines.append(chunk)
                    chunk = ch
                    chunk_w = w
                else:
                    chunk += ch
                    chunk_w += w
            if chunk:
                lines.append(chunk)
            i += 1
            continue
        if token['type'] == 'space':
            lines.append("".join(t['text'] for t in current_line_tokens))
            current_line_tokens = []
            current_line_width = 0
            i += 1
            continue
        first_char = token['text'][0]
        if first_char in prohibited_starts:
            if current_line_tokens:
                last_token = current_line_tokens.pop()
                current_line_width -= last_token['width']
                i -= 1
                if current_line_tokens:
                    lines.append("".join(t['text'] for t in current_line_tokens))
                    current_line_tokens = []
                    current_line_width = 0
                    continue
                else:
                    current_line_tokens.append(last_token)
                    current_line_tokens.append(token)
                    lines.append("".join(t['text'] for t in current_line_tokens))
                    current_line_tokens = []
                    current_line_width = 0
                    i += 2
                    continue
            else:
                lines.append(token['text'])
                i += 1
        else:
            strong_break_found_idx = -1
            if current_line_width > limit * 0.7:
                lookback_range = range(len(current_line_tokens) - 1,
                                       max(-1, len(current_line_tokens) - 10), -1)
                for idx in lookback_range:
                    t_text = current_line_tokens[idx]['text']
                    if t_text and t_text[-1] in ".,;:!?":
                        strong_break_found_idx = idx
                        break
            if strong_break_found_idx != -1:
                keep_tokens = current_line_tokens[:strong_break_found_idx + 1]
                reject_tokens = current_line_tokens[strong_break_found_idx + 1:]
                lines.append("".join(t['text'] for t in keep_tokens))
                i -= len(reject_tokens)
                current_line_tokens = []
                current_line_width = 0
                continue
            lines.append("".join(t['text'] for t in current_line_tokens))
            current_line_tokens = []
            current_line_width = 0

    if current_line_tokens:
        lines.append("".join(t['text'] for t in current_line_tokens))
    return lines


def _collapse_repeats(text, min_run, suffix="..."):
    if not text or min_run <= 1:
        return text
    pattern = re.compile(r"(.)\1{" + str(max(1, min_run - 1)) + r",}")
    return pattern.sub(lambda m: (m.group(1) * 3) + suffix, text)


def _is_spammy_line(text, ratio, min_len):
    if not text:
        return False
    chars = [c for c in text if not c.isspace()]
    if len(chars) < min_len:
        return False
    top = Counter(chars).most_common(1)[0][1]
    return (top / len(chars)) >= ratio


def sanitize_subtitle_line(text, repeat_min_run, repeat_ratio, truncate_suffix="..."):
    if not text:
        return ""
    cleaned = _collapse_repeats(text, repeat_min_run, truncate_suffix)
    if _is_spammy_line(cleaned, repeat_ratio, repeat_min_run):
        return ""
    return cleaned


def hex_to_libass_color(hex_color):
    if not hex_color or not hex_color.startswith("#"):
        return "&H000000"
    hex_val = hex_color.lstrip('#')
    if len(hex_val) != 6:
        return "&H000000"
    r, g, b = tuple(int(hex_val[i:i + 2], 16) for i in (0, 2, 4))
    return f"&H{b:02X}{g:02X}{r:02X}"



def _should_apply_hdr_to_sdr_lut(options, info=None, info_bot=None):
    """
    Returns True if an HDR source is being converted to SDR output using a 3D .cube LUT.
    """
    if not options:
        return False
    if options.get("output_format") != "sdr":
        return False
    if not bool(options.get("hdr_to_sdr_lut", DEFAULT_HDR_TO_SDR_LUT)):
        return False
    if bool(options.get("_hdr_to_sdr_lut_applied", False)):
        return False
    lut = str(options.get("lut_file", DEFAULT_LUT_PATH)).strip()
    if not lut or not os.path.exists(lut):
        return False
    # Check if either main or secondary input is HDR
    is_top_hdr = bool((info or {}).get("is_hdr"))
    is_bot_hdr = bool((info_bot or {}).get("is_hdr"))
    return is_top_hdr or is_bot_hdr


def _can_defer_hdr_to_sdr_lut_to_nvencc(options, info=None, info_bot=None, orientation=None):
    """
    Returns True if an HDR-to-SDR 3D LUT conversion in an FFmpeg preprocessor
    pass (nvencc_with_ffmpeg) can be deferred to NVEncC's GPU --vpp-colorspace
    filter instead of running on CPU in FFmpeg.
    """
    if not _should_apply_hdr_to_sdr_lut(options, info, info_bot):
        return False
    if orientation == "hybrid-duo (dual source)" and info_bot is not None:
        is_top_hdr = bool((info or {}).get("is_hdr"))
        is_bot_hdr = bool((info_bot or {}).get("is_hdr"))
        if is_top_hdr != is_bot_hdr:
            return False
    return True


def _should_embed_hdr_lut(options):
    """
    Returns True if an HDR video render should embed a .cube LUT inside the output MKV container.
    """
    if not options:
        return False
    if options.get("output_format") != "hdr":
        return False
    if not bool(options.get("hdr_embed_lut", DEFAULT_HDR_EMBED_LUT)):
        return False
    lut = str(options.get("hdr_lut_file", DEFAULT_HDR_LUT_PATH)).strip()
    return bool(lut and os.path.exists(lut))


def _should_precompensate_hdr_colors(options):
    """
    Returns True if subtitle/title ASS colors should be pre-compensated from sRGB to BT.2020 PQ.
    This should ONLY happen when burning onto a canvas that is ALREADY in HDR color space.
    When TrueHDR AI is going to convert the SDR video frame (with subtitles burned in) to HDR,
    we must keep native sRGB colors so TrueHDR AI converts the subtitle colors correctly.
    """
    if not options:
        return False
    is_hdr_output = options.get('output_format') in ('hdr', 'dolby_vision')
    if not is_hdr_output:
        return False
    is_s2h = bool(options.get('sdr_to_hdr', False))
    truehdr_done = bool(options.get('_truehdr_preprocessed', False))
    if is_s2h and not truehdr_done:
        return False
    return True


def srgb_hex_to_bt2020_pq_hex(srgb_hex, target_nits=1000):
    """
    Converts an SDR sRGB hex color to an HDR BT.2020 PQ hex color.
    This pre-compensates the color so it appears correct when burned
    into an HDR video and viewed on an HDR display (or tone-mapped to SDR).

    target_nits: The luminance of SDR white in HDR.
                 ITU-R BT.2408 recommends 203 nits for graphics/subtitles.
    """
    srgb_hex = srgb_hex.lstrip('#')
    if len(srgb_hex) != 6:
        return srgb_hex

    # 1. Parse hex to normalized sRGB [0.0, 1.0]
    r_srgb, g_srgb, b_srgb = [int(srgb_hex[i:i+2], 16) / 255.0 for i in (0, 2, 4)]

    # 2. Linearize sRGB (BT.709)
    def linearize(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r_lin = linearize(r_srgb)
    g_lin = linearize(g_srgb)
    b_lin = linearize(b_srgb)

    # 3. Convert BT.709 to BT.2020 (linear light)
    r_2020 = 0.6274 * r_lin + 0.3293 * g_lin + 0.0433 * b_lin
    g_2020 = 0.0691 * r_lin + 0.9195 * g_lin + 0.0114 * b_lin
    b_2020 = 0.0164 * r_lin + 0.0880 * g_lin + 0.8956 * b_lin

    # 4. Apply PQ (SMPTE ST 2084) transfer function
    def pq_st2084(c):
        L = c * target_nits
        m1 = 2610 / 16384
        m2 = 2523 / 4096 * 128
        c1 = 3424 / 4096
        c2 = 2413 / 4096 * 32
        c3 = 2392 / 4096 * 32

        L_norm = L / 10000.0
        L_m1 = L_norm ** m1
        num = c1 + c2 * L_m1
        den = 1 + c3 * L_m1
        return (num / den) ** m2

    r_pq = pq_st2084(r_2020)
    g_pq = pq_st2084(g_2020)
    b_pq = pq_st2084(b_2020)

    # 5. Quantize back to 8-bit
    r_8 = int(round(max(0.0, min(1.0, r_pq)) * 255))
    g_8 = int(round(max(0.0, min(1.0, g_pq)) * 255))
    b_8 = int(round(max(0.0, min(1.0, b_pq)) * 255))

    return f"#{r_8:02X}{g_8:02X}{b_8:02X}"


def alpha_to_libass_alpha(alpha_val):
    return f"&H{alpha_val:02X}"


def _safe_alpha(val, default=0):
    """Coerce an alpha value (0 = opaque, 255 = invisible) to a clamped int."""
    try:
        return max(0, min(255, int(float(val))))
    except (ValueError, TypeError):
        return default


def build_ass_text_events(layer, start_ass, end_ass, style, text, *, fill_alpha, outline_alpha,
                          shadow_alpha, shadow_x, shadow_y, shadow_blur, blur_shadow_only,
                          pre_tags="", post_override="", shadow_spread=0, blur_mode="gaussian",
                          outline_width=None, border_style="1"):
    """Build ASS Dialogue line(s) for a text event with shadow styling.

    blur_shadow_only=False -> single line; \\blur softens outline AND shadow (legacy look).
    blur_shadow_only=True  -> two layers: `layer` holds only the blurred shadow (fill and
                              outline fully transparent), `layer + 1` holds the crisp text
                              with no shadow and no blur. Both share the same positioning,
                              and libass collision handling is per-layer, so they stay aligned.
    Returns a list of Dialogue strings.
    """
    fa = alpha_to_libass_alpha(_safe_alpha(fill_alpha))
    oa = alpha_to_libass_alpha(_safe_alpha(outline_alpha))
    sa_val = _safe_alpha(shadow_alpha)
    sa = alpha_to_libass_alpha(sa_val)
    blur_cmd = "\\be" if str(blur_mode).lower() == "edge" else "\\blur"
    blur_tag = f"{blur_cmd}{shadow_blur}"

    spread_val = 0.0
    try:
        if shadow_spread is not None:
            spread_val = float(shadow_spread)
    except (ValueError, TypeError):
        spread_val = 0.0

    base_outline = 0.0
    if outline_width is not None:
        try:
            base_outline = float(outline_width)
        except (ValueError, TypeError):
            base_outline = 0.0

    shadow_tags = f"\\xshad{shadow_x}\\yshad{shadow_y}"
    effective_blur_shadow_only = blur_shadow_only or (spread_val != 0.0)
    if not effective_blur_shadow_only:
        bord_tag = f"\\bord{max(0.0, base_outline + spread_val):.2f}" if (spread_val != 0.0 and outline_width is not None) else ""
        tags = f"{pre_tags}\\1a{fa}\\3a{oa}\\4a{sa}{shadow_tags}{bord_tag}{blur_tag}"
        return [f"Dialogue: {layer},{start_ass},{end_ass},{style},,0,0,0,,{{{tags}}}{post_override}{text}"]
    events = []
    if sa_val < 255:
        shadow_bord = f"\\bord{max(0.0, base_outline + spread_val):.2f}" if (spread_val != 0.0 and outline_width is not None) else ""
        # NOTE: fill/outline must be &HFE& (1/255 opacity, visually invisible), NOT &HFF&.
        # libass knocks the fill shape out of the shadow when \1a is fully transparent,
        # which leaves only a thin hollow outline-ring shadow that blur/alpha then erase.
        # The near-invisible fill is fully covered by the crisp text on `layer + 1`.
        shadow_only_tags = (f"{pre_tags}\\1a&HFE&\\3a&HFE&\\4a{sa}{shadow_tags}{shadow_bord}{blur_tag}")
        events.append(
            f"Dialogue: {layer},{start_ass},{end_ass},{style},,0,0,0,,{{{shadow_only_tags}}}{post_override}{text}")
    text_bord = f"\\bord{base_outline:.2f}" if (spread_val != 0.0 and outline_width is not None) else ""
    text_tags = f"{pre_tags}\\1a{fa}\\3a{oa}\\4a&HFF&\\shad0\\blur0{text_bord}"
    events.append(
        f"Dialogue: {layer + 1},{start_ass},{end_ass},{style},,0,0,0,,{{{text_tags}}}{post_override}{text}")
    return events


REF_SHORT_SIDE = 1080.0


def compute_resolution_scale_factor(target_w, target_h, options=None):
    """Return the linear scale factor of (target_w, target_h) relative to a
    1080p short-side reference canvas (1.0 at 1080p, 2/3 at 720p, 2.0 at
    2160p/4K, 4.0 at 4320p/8K).

    Handles all orientations (horizontal, vertical, original, hybrid
    stacked, hybrid-duo side-by-side / stacked) and aspect handlings
    (fixed aspect ratios and merged_aspect='auto').
    """
    try:
        w = int(target_w)
        h = int(target_h)
    except (TypeError, ValueError):
        return 1.0
    if w <= 0 or h <= 0:
        return 1.0
    anchor = min(w, h)
    if options:
        orient = str(options.get("orientation", "")).lower()
        if orient in ("hybrid (stacked)", "hybrid-duo (dual source)"):
            merged = str(options.get("merged_aspect", "9:16")).lower()
            layout = str(options.get("hybrid_layout", "auto")).lower()
            if layout not in ("stacked", "side_by_side"):
                if not merged or merged == "auto":
                    layout = "stacked"
                else:
                    try:
                        num, den = map(int, merged.split(":"))
                        layout = "side_by_side" if num >= den else "stacked"
                    except Exception:
                        layout = "stacked"
            if merged == "auto":
                anchor = h if layout == "side_by_side" else w
            else:
                try:
                    num, den = map(int, merged.split(":"))
                    anchor = h if num >= den else w
                except Exception:
                    anchor = min(w, h)
    return max(0.1, float(anchor) / REF_SHORT_SIDE)


def create_temporary_ass_file(srt_path, options, target_res=None):
    global CURRENT_TEMP_FILE
    try:
        with open(srt_path, 'r', encoding='utf-8', errors='replace') as f:
            srt_content = f.read()
    except Exception as e:
        print(f"[ERROR] Could not read SRT file {srt_path}: {e}")
        return None

    play_res_x, play_res_y = target_res if target_res else (1920, 1080)
    res_scale = compute_resolution_scale_factor(play_res_x, play_res_y, options)
    font_name = options.get('subtitle_font', DEFAULT_SUBTITLE_FONT)
    font_size = options.get('subtitle_font_size', DEFAULT_SUBTITLE_FONT_SIZE)
    bold_flag = "-1" if options.get('subtitle_bold', DEFAULT_SUBTITLE_BOLD) else "0"
    italic_flag = "-1" if options.get('subtitle_italic', DEFAULT_SUBTITLE_ITALIC) else "0"
    underline_flag = "-1" if options.get('subtitle_underline', DEFAULT_SUBTITLE_UNDERLINE) else "0"
    margin_v = options.get('subtitle_margin_v', DEFAULT_SUBTITLE_MARGIN_V)
    margin_l = options.get('subtitle_margin_l', DEFAULT_SUBTITLE_MARGIN_L)
    margin_r = options.get('subtitle_margin_r', DEFAULT_SUBTITLE_MARGIN_R)
    seam_h_offset = options.get('subtitle_seam_h_offset', DEFAULT_SUBTITLE_SEAM_H_OFFSET)
    seam_v_offset = options.get('subtitle_seam_v_offset', DEFAULT_SUBTITLE_SEAM_V_OFFSET)
    try:
        sub_spacing = round(float(options.get('subtitle_spacing', DEFAULT_SUBTITLE_SPACING)) * res_scale, 2)
    except (ValueError, TypeError):
        sub_spacing = 0.0
    try:
        sub_line_spacing = float(options.get('subtitle_line_spacing', DEFAULT_SUBTITLE_LINE_SPACING)) * res_scale
    except (ValueError, TypeError):
        sub_line_spacing = 0.0
    sub_bg_enabled = bool(options.get('subtitle_bg_enabled', DEFAULT_SUBTITLE_BG_ENABLED))
    sub_bg_mode = options.get('subtitle_bg_mode', DEFAULT_SUBTITLE_BG_MODE)
    sub_bg_color_hex = options.get('subtitle_bg_color', DEFAULT_SUBTITLE_BG_COLOR)
    try:
        sub_bg_alpha_val = int(options.get('subtitle_bg_alpha', DEFAULT_SUBTITLE_BG_ALPHA))
    except (ValueError, TypeError):
        sub_bg_alpha_val = 0
    try:
        sub_bg_radius = float(options.get('subtitle_bg_radius', DEFAULT_SUBTITLE_BG_RADIUS)) * res_scale
    except (ValueError, TypeError):
        sub_bg_radius = 16.0 * res_scale
    try:
        sub_pad_x = float(options.get('subtitle_bg_pad_x', DEFAULT_SUBTITLE_BG_PAD_X)) * res_scale
    except (ValueError, TypeError):
        sub_pad_x = 20.0 * res_scale
    try:
        sub_pad_y = float(options.get('subtitle_bg_pad_y', DEFAULT_SUBTITLE_BG_PAD_Y)) * res_scale
    except (ValueError, TypeError):
        sub_pad_y = 10.0 * res_scale
    align_map = {"top": 8, "middle": 5, "bottom": 2, "seam": 2}
    alignment = align_map.get(options.get('subtitle_alignment', 'bottom'), 2)
    reformat_subs = options.get('reformat_subtitles', DEFAULT_REFORMAT_SUBTITLES)
    try:
        user_wrap_limit = int(options.get('wrap_limit', DEFAULT_WRAP_LIMIT))
    except (ValueError, TypeError):
        user_wrap_limit = 0
    try:
        m_v_offset = float(margin_v) * res_scale
    except (ValueError, TypeError):
        m_v_offset = 0.0
    try:
        f_size = max(1.0, float(font_size) * res_scale)
    except (ValueError, TypeError):
        f_size = max(1.0, 32.0 * res_scale)
    try:
        m_l = float(margin_l) * res_scale
    except (ValueError, TypeError):
        m_l = 50.0 * res_scale
    try:
        m_r = float(margin_r) * res_scale
    except (ValueError, TypeError):
        m_r = 50.0 * res_scale
    scaled_font_size = max(1, int(round(f_size)))
    scaled_margin_l = max(0, int(round(m_l)))
    scaled_margin_r = max(0, int(round(m_r)))
    scaled_margin_v = max(0, int(round(m_v_offset)))
    available_width = play_res_x - m_l - m_r
    if user_wrap_limit > 0:
        final_limit = user_wrap_limit
    else:
        fn_lower = font_name.lower()
        is_heavy = any(k in fn_lower for k in ('blk', 'black', 'heavy', 'ultra',
                                               'extrabold', 'extra bold', 'impact'))
        is_bold = options.get('subtitle_bold', DEFAULT_SUBTITLE_BOLD)
        if is_heavy:
            width_mult = 0.85
        elif is_bold:
            width_mult = 0.70
        else:
            width_mult = 0.55
        unit_width_px = f_size * width_mult
        if unit_width_px < 1:
            unit_width_px = 10
        final_limit = max(10, int(available_width / unit_width_px))
    try:
        max_lines = int(options.get('subtitle_max_lines', DEFAULT_SUBTITLE_MAX_LINES))
    except (ValueError, TypeError):
        max_lines = int(DEFAULT_SUBTITLE_MAX_LINES)
    try:
        repeat_min_run = int(options.get('subtitle_repeat_min_run', DEFAULT_SUBTITLE_REPEAT_MIN_RUN))
    except (ValueError, TypeError):
        repeat_min_run = int(DEFAULT_SUBTITLE_REPEAT_MIN_RUN)
    try:
        repeat_ratio = float(options.get('subtitle_repeat_ratio', DEFAULT_SUBTITLE_REPEAT_RATIO))
    except (ValueError, TypeError):
        repeat_ratio = float(DEFAULT_SUBTITLE_REPEAT_RATIO)
    truncate_suffix = "..."
    # === PATCH: HDR Subtitle Color Pre-compensation ===
    _is_hdr = _should_precompensate_hdr_colors(options)

    fill_color_hex = options.get('fill_color', DEFAULT_FILL_COLOR)
    if _is_hdr:
        fill_color_hex = srgb_hex_to_bt2020_pq_hex(fill_color_hex)

    fill_alpha_val = options.get('fill_alpha', DEFAULT_FILL_ALPHA)

    outline_color_hex = options.get('outline_color', DEFAULT_OUTLINE_COLOR)
    if _is_hdr:
        outline_color_hex = srgb_hex_to_bt2020_pq_hex(outline_color_hex)

    outline_alpha_val = options.get('outline_alpha', DEFAULT_OUTLINE_ALPHA)
    try:
        outline_width = round(float(options.get('outline_width', DEFAULT_OUTLINE_WIDTH)) * res_scale, 2)
    except (ValueError, TypeError):
        outline_width = round(float(DEFAULT_OUTLINE_WIDTH) * res_scale, 2)

    shadow_color_hex = options.get('shadow_color', DEFAULT_SHADOW_COLOR)
    if _is_hdr:
        shadow_color_hex = srgb_hex_to_bt2020_pq_hex(shadow_color_hex)
        if sub_bg_color_hex:
            sub_bg_color_hex = srgb_hex_to_bt2020_pq_hex(sub_bg_color_hex)

    shadow_alpha_val = options.get('shadow_alpha', DEFAULT_SHADOW_ALPHA)
    try:
        shadow_offset_x = round(float(options.get('shadow_offset_x', DEFAULT_SHADOW_OFFSET_X)) * res_scale, 2)
    except (ValueError, TypeError):
        shadow_offset_x = round(float(DEFAULT_SHADOW_OFFSET_X) * res_scale, 2)
    try:
        shadow_offset_y = round(float(options.get('shadow_offset_y', DEFAULT_SHADOW_OFFSET_Y)) * res_scale, 2)
    except (ValueError, TypeError):
        shadow_offset_y = round(float(DEFAULT_SHADOW_OFFSET_Y) * res_scale, 2)
    try:
        shadow_blur = round(float(options.get('shadow_blur', DEFAULT_SHADOW_BLUR)) * res_scale, 2)
    except (ValueError, TypeError):
        shadow_blur = round(float(DEFAULT_SHADOW_BLUR) * res_scale, 2)
    try:
        shadow_spread_val = round(float(options.get('shadow_spread', DEFAULT_SHADOW_SPREAD)) * res_scale, 2)
    except (ValueError, TypeError):
        shadow_spread_val = round(float(DEFAULT_SHADOW_SPREAD) * res_scale, 2)
    shadow_blur_mode_val = options.get('shadow_blur_mode', DEFAULT_SHADOW_BLUR_MODE)
    border_style_val = str(options.get('subtitle_border_style', DEFAULT_SUBTITLE_BORDER_STYLE)).strip()
    if border_style_val not in ("1", "3"):
        border_style_val = "1"
    style_main = (
        f"Style: Main,{font_name},{scaled_font_size},"
        f"{hex_to_libass_color(fill_color_hex)},&HFF000000,"
        f"{hex_to_libass_color(outline_color_hex)},"
        f"{hex_to_libass_color(shadow_color_hex)},"
        f"{bold_flag},{italic_flag},{underline_flag},0,100,100,{sub_spacing},0,{border_style_val},"
        f"{outline_width},{shadow_offset_y},{alignment},{scaled_margin_l},{scaled_margin_r},{scaled_margin_v},1"
    )
    sub_bg_style = ""
    if sub_bg_enabled:
        sub_bg_style = (
            f"Style: __VID_SUB_BG__,{font_name},{scaled_font_size},"
            f"&H00000000,&HFF000000,&HFF000000,&HFF000000,"
            f"0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n"
        )
    header = f"""[Script Info]
Title: Corrected Single-Layer Subtitle File
ScriptType: v4.00+
WrapStyle: 2
PlayResX: {play_res_x}
PlayResY: {play_res_y}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{style_main}
{sub_bg_style}[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    dialogue_lines = []
    srt_blocks = re.findall(
        r'(\d+)\s*\n(\d{2}:\d{2}:\d{2}[.,]\d{3}) --> (\d{2}:\d{2}:\d{2}[.,]\d{3})\s*\n(.*?)(?=\n\n|\Z)',
        srt_content, re.DOTALL)
    for block in srt_blocks:
        _, start_time, end_time, text = block
        clean_text = re.sub(r'<[^>]+>', '', text)
        start_ass = start_time.replace(',', '.')[:-1]
        end_ass = end_time.replace(',', '.')[:-1]
        if reformat_subs:
            multiline_wrap = options.get("preserve_multiline_subs", DEFAULT_MULTILINE_WRAP)
            if multiline_wrap or len(clean_text.splitlines()) > 1:
                raw_lines = [line.strip() for line in clean_text.splitlines()]
                raw_lines = [line for line in raw_lines if line]
                sanitized_lines = [
                    sanitize_subtitle_line(line, repeat_min_run, repeat_ratio,
                                           truncate_suffix=truncate_suffix)
                    for line in raw_lines
                ]
                sanitized_lines = [line for line in sanitized_lines if line]
                if not sanitized_lines:
                    continue
                if max_lines > 0 and len(sanitized_lines) > max_lines:
                    sanitized_lines = sanitized_lines[:max_lines]
                wrapped_per_block = []
                for line in sanitized_lines:
                    wrapped = smart_wrap_text(line, limit=final_limit)
                    if not wrapped or (len(wrapped) == 1 and len(wrapped[0].strip()) <= 2):
                        wrapped_per_block.append("")
                    else:
                        wrapped_per_block.extend(wrapped)
                if len(sanitized_lines) > 0:
                    text_ass = '\\n'.join('\\N'.join(block) for block in [wrapped_per_block])
                else:
                    continue
            else:
                single_line_text = ' '.join(clean_text.strip().split())
                single_line_text = sanitize_subtitle_line(single_line_text, repeat_min_run, repeat_ratio,
                                                          truncate_suffix=truncate_suffix)
                if not single_line_text:
                    continue
                wrapped_lines = smart_wrap_text(single_line_text, limit=final_limit)
                if max_lines > 0 and len(wrapped_lines) > max_lines:
                    wrapped_lines = wrapped_lines[:max_lines]
                    last = wrapped_lines[-1].rstrip()
                    if len(last) + len(truncate_suffix) > final_limit:
                        last = last[:max(0, final_limit - len(truncate_suffix))]
                    wrapped_lines[-1] = last + truncate_suffix
                text_ass = '\\N'.join(wrapped_lines)
        elif not reformat_subs and len(clean_text.splitlines()) > 1:
            raw_lines = [line.strip() for line in clean_text.splitlines()]
            cleaned_lines = [
                sanitize_subtitle_line(line, repeat_min_run, repeat_ratio, truncate_suffix=truncate_suffix)
                for line in raw_lines
            ]
            cleaned_lines = [line for line in cleaned_lines if line]
            text_ass = ""
            if not cleaned_lines:
                continue
            if max_lines > 0 and len(cleaned_lines) > max_lines:
                cleaned_lines = cleaned_lines[:max_lines]
                last = cleaned_lines[-1].rstrip()
                if len(last) + len(truncate_suffix) > final_limit:
                    last = last[:max(0, final_limit - len(truncate_suffix))]
                cleaned_lines[-1] = last + truncate_suffix
            if cleaned_lines and (max_lines <= 0 or max_lines >= len(cleaned_lines)):
                text_ass = '\\N'.join(smart_wrap_text(cleaned_lines[0], limit=final_limit))
        elif not reformat_subs:
            text_ass = ""
        else:
            cleaned_text = clean_text.strip()
            if not cleaned_text:
                continue
            sanitized_single = sanitize_subtitle_line(cleaned_text, repeat_min_run, repeat_ratio,
                                                      truncate_suffix=truncate_suffix)
            if not sanitized_single:
                continue
            wrapped_lines = smart_wrap_text(sanitized_single, limit=final_limit)
            if max_lines > 0 and len(wrapped_lines) > max_lines:
                wrapped_lines = wrapped_lines[:max_lines]
                last = wrapped_lines[-1].rstrip()
                if len(last) + len(truncate_suffix) > final_limit:
                    last = last[:max(0, final_limit - len(truncate_suffix))]
                wrapped_lines[-1] = last + truncate_suffix
            text_ass = '\\N'.join(wrapped_lines)
        # Fill/outline/shadow alpha, shadow offsets and blur are emitted by build_ass_text_events().
        pos_override = ""
        cx = (m_l + (play_res_x - m_r)) / 2.0
        align_mode = options.get("subtitle_alignment", "bottom")
        if align_mode == "seam" and ("calculated_pos" in options or "seam_pos" in options):
            x, y = options.get("calculated_pos") or options.get("seam_pos")
            try:
                ho = float(seam_h_offset) * res_scale
                vo = float(seam_v_offset) * res_scale
            except (ValueError, TypeError):
                ho = 0.0
                vo = 0.0
            pos_override = fr"{{\an5\pos({(x + ho):.1f},{(y - vo):.1f})}}"
        elif align_mode == "middle":
            cy = (play_res_y / 2.0) + m_v_offset
            pos_override = fr"{{\an5\pos({cx:.1f},{cy:.1f})}}"

        if sub_bg_enabled or abs(sub_line_spacing) > 1e-4:
            raw_lines = [l.strip() for l in re.split(r'\\N|\\n|\n', text_ass) if l.strip()]
            if not raw_lines:
                raw_lines = [text_ass] if text_ass else []
            if raw_lines:
                widths, line_h = measure_text_lines(
                    raw_lines, font_name, scaled_font_size,
                    is_bold=bool(options.get('subtitle_bold', DEFAULT_SUBTITLE_BOLD)),
                    is_italic=bool(options.get('subtitle_italic', DEFAULT_SUBTITLE_ITALIC))
                )
                widths = [w + sub_spacing * max(0, len(l) - 1) for w, l in zip(widths, raw_lines)]
                eff_widths = [w + (outline_width * 2) for w in widths]
                eff_line_h = line_h + (outline_width * 2)
                line_spacing_calc = max(eff_line_h, int(round(scaled_font_size * 1.25)))
                if sub_bg_enabled and sub_bg_mode == "pill":
                    line_spacing_calc = max(line_spacing_calc, eff_line_h + (sub_pad_y * 2) + (4.0 * res_scale))
                line_spacing_calc += sub_line_spacing
                total_h = ((len(raw_lines) - 1) * line_spacing_calc) + eff_line_h
                cue_cx = cx
                if align_mode == "seam" and ("calculated_pos" in options or "seam_pos" in options):
                    x, y = options.get("calculated_pos") or options.get("seam_pos")
                    try:
                        ho = float(seam_h_offset) * res_scale
                        vo = float(seam_v_offset) * res_scale
                    except (ValueError, TypeError):
                        ho = 0.0
                        vo = 0.0
                    cue_cx = x + ho
                    block_top = (y - vo) - (total_h / 2.0)
                elif align_mode == "top":
                    block_top = m_v_offset
                elif align_mode == "middle":
                    block_top = (play_res_y / 2.0) + m_v_offset - (total_h / 2.0)
                else:
                    block_top = (play_res_y - m_v_offset) - total_h

                if sub_bg_enabled:
                    color_tag = f"\\1c{hex_to_libass_color(sub_bg_color_hex)}\\1a&H{sub_bg_alpha_val:02X}"
                    if sub_bg_mode == "box":
                        max_w = max(eff_widths) if eff_widths else 100.0
                        path = generate_ass_rounded_rect(cue_cx - (max_w / 2.0) - sub_pad_x,
                                                         block_top - sub_pad_y,
                                                         cue_cx + (max_w / 2.0) + sub_pad_x,
                                                         block_top + total_h + sub_pad_y,
                                                         sub_bg_radius)
                        dialogue_lines.append(
                            f"Dialogue: 0,{start_ass},{end_ass},__VID_SUB_BG__,,0,0,0,,{{\\an7\\pos(0,0){color_tag}\\p1}}{path}")
                    else:
                        for lw, lcy in zip(eff_widths, [block_top + (eff_line_h / 2.0) + (i * line_spacing_calc) for i in range(len(raw_lines))]):
                            path = generate_ass_rounded_rect(cue_cx - (lw / 2.0) - sub_pad_x,
                                                             lcy - (eff_line_h / 2.0) - sub_pad_y,
                                                             cue_cx + (lw / 2.0) + sub_pad_x,
                                                             lcy + (eff_line_h / 2.0) + sub_pad_y,
                                                             sub_bg_radius)
                            dialogue_lines.append(
                                f"Dialogue: 0,{start_ass},{end_ass},__VID_SUB_BG__,,0,0,0,,{{\\an7\\pos(0,0){color_tag}\\p1}}{path}")
                for i, l_text in enumerate(raw_lines):
                    line_cy = block_top + (eff_line_h / 2.0) + (i * line_spacing_calc)
                    dialogue_lines.extend(build_ass_text_events(
                        1, start_ass, end_ass, "Main", l_text,
                        fill_alpha=fill_alpha_val, outline_alpha=outline_alpha_val, shadow_alpha=shadow_alpha_val,
                        shadow_x=shadow_offset_x, shadow_y=shadow_offset_y, shadow_blur=shadow_blur,
                        blur_shadow_only=bool(options.get("shadow_blur_only", DEFAULT_SHADOW_BLUR_ONLY)),
                        pre_tags="", post_override=fr"{{\an5\pos({cue_cx:.1f},{line_cy:.1f})}}",
                        shadow_spread=shadow_spread_val, blur_mode=shadow_blur_mode_val,
                        outline_width=outline_width, border_style=border_style_val))
        else:
            dialogue_lines.extend(build_ass_text_events(
                1, start_ass, end_ass, "Main", text_ass,
                fill_alpha=fill_alpha_val, outline_alpha=outline_alpha_val, shadow_alpha=shadow_alpha_val,
                shadow_x=shadow_offset_x, shadow_y=shadow_offset_y, shadow_blur=shadow_blur,
                blur_shadow_only=bool(options.get("shadow_blur_only", DEFAULT_SHADOW_BLUR_ONLY)),
                pre_tags="", post_override=pos_override,
                shadow_spread=shadow_spread_val, blur_mode=shadow_blur_mode_val,
                outline_width=outline_width, border_style=border_style_val))
    full_ass_content = header + "\n".join(dialogue_lines)
    filename = f"vid_temp_sub_{int(time.time() * 1000)}.ass"
    filepath = os.path.join(get_temp_work_dir(), filename)
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(full_ass_content)
        CURRENT_TEMP_FILE = filepath
        register_temp_file(filepath)
        return filepath
    except Exception as e:
        print(f"[ERROR] Could not create temporary ASS file: {e}")
        return None


def create_temporary_ass_passthrough_file(ass_path):
    global CURRENT_TEMP_FILE
    if not ass_path or not os.path.exists(ass_path):
        return None
    try:
        with open(ass_path, "r", encoding="utf-8", errors="replace") as src:
            ass_content = src.read()
    except Exception as e:
        print(f"[ERROR] Could not read ASS file {ass_path}: {e}")
        return None
    filename = f"vid_temp_sub_passthrough_{int(time.time() * 1000)}.ass"
    filepath = os.path.join(get_temp_work_dir(), filename)
    try:
        with open(filepath, "w", encoding="utf-8") as dst:
            dst.write(ass_content)
        CURRENT_TEMP_FILE = filepath
        register_temp_file(filepath)
        return filepath
    except Exception as e:
        print(f"[ERROR] Could not create temporary passthrough ASS file: {e}")
        return None


def _find_ass_section_bounds(lines, section_names):
    wanted = {name.lower() for name in section_names}
    start = None
    for i, line in enumerate(lines):
        stripped = line.strip().lower()
        if stripped in wanted:
            start = i
            break
    if start is None:
        return None, None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        stripped = lines[j].strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            end = j
            break
    return start, end


def create_merged_ass_for_nvencc(sub_ass_path, title_ass_path):
    global CURRENT_TEMP_FILE
    if sub_ass_path and not title_ass_path:
        return sub_ass_path
    if title_ass_path and not sub_ass_path:
        return title_ass_path
    if not sub_ass_path or not title_ass_path:
        return None
    try:
        with open(sub_ass_path, "r", encoding="utf-8", errors="replace") as sf:
            sub_lines = sf.read().splitlines()
        with open(title_ass_path, "r", encoding="utf-8", errors="replace") as tf:
            title_lines = tf.read().splitlines()
    except Exception as e:
        print(f"[ERROR] Could not read ASS inputs for NVEncC merge: {e}")
        return sub_ass_path
    title_style_lines = [ln for ln in title_lines if ln.startswith("Style: ")]
    title_event_lines = [ln for ln in title_lines if ln.startswith("Dialogue: ")]
    if not title_style_lines and not title_event_lines:
        return sub_ass_path
    style_start, style_end = _find_ass_section_bounds(sub_lines, {"[v4+ styles]", "[v4 styles]"})
    if style_start is None:
        return sub_ass_path
    event_start, event_end = _find_ass_section_bounds(sub_lines, {"[events]"})
    if event_start is None:
        return sub_ass_path
    merged_lines = list(sub_lines)
    insert_at_styles = style_end
    for style_line in title_style_lines:
        if style_line not in merged_lines:
            merged_lines.insert(insert_at_styles, style_line)
            insert_at_styles += 1
    if insert_at_styles != style_end and event_start >= style_end:
        shift = insert_at_styles - style_end
        event_start += shift
        event_end += shift
    insert_at_events = event_end
    for event_line in title_event_lines:
        merged_lines.insert(insert_at_events, event_line)
        insert_at_events += 1
    filename = f"vid_temp_sub_merged_{int(time.time() * 1000)}.ass"
    filepath = os.path.join(get_temp_work_dir(), filename)
    try:
        with open(filepath, "w", encoding="utf-8") as out_f:
            out_f.write("\n".join(merged_lines) + "\n")
        CURRENT_TEMP_FILE = filepath
        register_temp_file(filepath)
        return filepath
    except Exception as e:
        print(f"[ERROR] Could not create merged ASS file: {e}")
        return sub_ass_path


def check_font_compatibility_for_text(text, font_name):
    """
    Checks if characters in `text` are supported by font_name.
    Returns a dictionary with missing character info if incompatible glyphs exist.
    """
    if not text or not font_name:
        return None

    clean_text = re.sub(r'<[^>]+>', '', text)
    clean_text = re.sub(r'\{[^}]+\}', '', clean_text)
    clean_text = re.sub(r'\d{2}:\d{2}:\d{2}[.,]\d{3}', '', clean_text)

    unique_chars = {ch for ch in clean_text if not ch.isspace() and ord(ch) > 127}
    if not unique_chars:
        return None

    missing_samples = []
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            hdc = ctypes.windll.user32.GetDC(0)
            hfont = ctypes.windll.gdi32.CreateFontW(
                0, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 0, 0, font_name)
            old_font = ctypes.windll.gdi32.SelectObject(hdc, hfont)

            for ch in unique_chars:
                code_unit = ord(ch)
                if code_unit > 0xFFFF:
                    missing_samples.append(ch)
                    continue
                wchars = (wintypes.WCHAR * 1)(ch)
                glyphs = (wintypes.WORD * 1)()
                res = ctypes.windll.gdi32.GetGlyphIndicesW(hdc, wchars, 1, glyphs, 1)
                if res == 0xFFFF or glyphs[0] == 0 or glyphs[0] == 0xFFFF:
                    missing_samples.append(ch)

            ctypes.windll.gdi32.SelectObject(hdc, old_font)
            ctypes.windll.gdi32.DeleteObject(hfont)
            ctypes.windll.user32.ReleaseDC(0, hdc)
        except Exception:
            for ch in unique_chars:
                if ord(ch) >= 0x0400:
                    missing_samples.append(ch)
    else:
        for ch in unique_chars:
            if ord(ch) >= 0x0400:
                missing_samples.append(ch)

    if missing_samples:
        return {
            "total_missing": len(missing_samples),
            "samples": missing_samples[:10],
            "font_name": font_name
        }
    return None


def check_subtitle_font_compatibility(subtitle_file, font_name):
    """
    Checks if characters in a subtitle file are supported by font_name.
    Returns a dictionary with missing character info if incompatible glyphs exist.
    """
    if not subtitle_file or not os.path.exists(subtitle_file):
        return None
    try:
        with open(subtitle_file, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
    except Exception:
        return None
    return check_font_compatibility_for_text(content, font_name)


def generate_ass_rounded_rect(x1, y1, x2, y2, radius):
    w = max(0.0, float(x2 - x1))
    h = max(0.0, float(y2 - y1))
    r = min(float(radius), w / 2.0, h / 2.0)
    if r <= 0:
        return f"m {x1:.1f} {y1:.1f} l {x2:.1f} {y1:.1f} l {x2:.1f} {y2:.1f} l {x1:.1f} {y2:.1f}"
    c = r * 0.5522847498
    top_y, bot_y, left_x, right_x = y1, y2, x1, x2
    return " ".join([
        f"m {left_x + r:.1f} {top_y:.1f}",
        f"l {right_x - r:.1f} {top_y:.1f}",
        f"b {right_x - r + c:.1f} {top_y:.1f} {right_x:.1f} {top_y + r - c:.1f} {right_x:.1f} {top_y + r:.1f}",
        f"l {right_x:.1f} {bot_y - r:.1f}",
        f"b {right_x:.1f} {bot_y - r + c:.1f} {right_x - r + c:.1f} {bot_y:.1f} {right_x - r:.1f} {bot_y:.1f}",
        f"l {left_x + r:.1f} {bot_y:.1f}",
        f"b {left_x + r - c:.1f} {bot_y:.1f} {left_x:.1f} {bot_y - r + c:.1f} {left_x:.1f} {bot_y - r:.1f}",
        f"l {left_x:.1f} {top_y + r:.1f}",
        f"b {left_x:.1f} {top_y + r - c:.1f} {left_x + r - c:.1f} {top_y:.1f} {left_x + r:.1f} {top_y:.1f}",
    ])


def _measure_text_gdi(lines, font_name, font_size_px, is_bold=False, is_italic=False):
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        gdi32.CreateFontW.argtypes = [wintypes.INT]*5 + [wintypes.DWORD]*4 + [wintypes.DWORD]*4 + [wintypes.LPCWSTR]
        gdi32.CreateFontW.restype = wintypes.HFONT
        gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        gdi32.SelectObject.restype = wintypes.HGDIOBJ
        gdi32.GetTextExtentPoint32W.argtypes = [wintypes.HDC, wintypes.LPCWSTR,
                                                wintypes.INT, ctypes.POINTER(wintypes.SIZE)]
        gdi32.GetTextExtentPoint32W.restype = wintypes.BOOL
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteObject.restype = wintypes.BOOL
        user32.GetDC.argtypes = [wintypes.HWND]
        user32.GetDC.restype = wintypes.HDC
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.ReleaseDC.restype = wintypes.INT
        hdc = user32.GetDC(0)
        if not hdc:
            return None
        weight = 700 if is_bold else 400
        fn_lower = font_name.lower()
        if any(k in fn_lower for k in ('blk', 'black', 'heavy', 'ultra', 'extrabold', 'extra bold')):
            weight = 900
        elif 'bold' in fn_lower:
            weight = 700
        elif any(k in fn_lower for k in ('light', 'thin')):
            weight = 300
        hfont = gdi32.CreateFontW(-int(font_size_px), 0, 0, 0, weight,
                                  1 if is_italic else 0, 0, 0, 1, 0, 0, 5, 0, font_name)
        if not hfont:
            user32.ReleaseDC(0, hdc)
            return None
        old_font = gdi32.SelectObject(hdc, hfont)
        widths = []
        for line in lines:
            if not line:
                widths.append(0.0)
                continue
            size = wintypes.SIZE()
            if gdi32.GetTextExtentPoint32W(hdc, str(line), len(line), ctypes.byref(size)):
                widths.append(float(size.cx))
            else:
                widths.append(float(len(line) * font_size_px * 0.6))
        line_height = int(round(font_size_px * 1.25))
        gdi32.SelectObject(hdc, old_font)
        gdi32.DeleteObject(hfont)
        user32.ReleaseDC(0, hdc)
        return widths, line_height
    except Exception:
        return None


def measure_text_lines(lines, font_name, font_size, is_bold=False, is_italic=False):
    font_size_px = max(8, int(round(float(font_size))))
    line_height = int(round(font_size_px * 1.25))
    gdi_res = _measure_text_gdi(lines, font_name, font_size_px, is_bold=is_bold, is_italic=is_italic)
    if gdi_res is not None:
        widths, line_h = gdi_res
        if widths and any(w > 0 for w in widths):
            return widths, line_h
    try:
        import tkinter.font as tkFont
        f = tkFont.Font(family=font_name, size=-font_size_px,
                        weight='bold' if is_bold else 'normal',
                        slant='italic' if is_italic else 'roman')
        return ([float(f.measure(line)) for line in lines],
                f.metrics().get('linespace', int(round(font_size_px * 1.25))))
    except Exception:
        pass
    widths = []
    fn_lower = font_name.lower()
    is_heavy = any(k in fn_lower for k in ('blk', 'black', 'heavy', 'ultra',
                                           'extrabold', 'extra bold', 'impact'))
    weight_mult = 1.18 if is_heavy else (1.08 if is_bold else 1.0)
    for line in lines:
        w = 0.0
        for ch in line:
            if ch in 'WM@%mw':
                w += font_size_px * 0.95
            elif ch.isupper() or ch in '0123456789':
                w += font_size_px * 0.70
            elif ch in 'ijl!|:;.,\'"`':
                w += font_size_px * 0.28
            elif ch in 'frt':
                w += font_size_px * 0.38
            elif ch == ' ':
                w += font_size_px * 0.30
            else:
                w += font_size_px * 0.55
        widths.append(w * weight_mult)
    return widths, line_height


def create_title_ass_file(title_text, options, target_res=None):
    global CURRENT_TEMP_FILE
    play_res_x, play_res_y = target_res if target_res else (1920, 1080)
    res_scale = compute_resolution_scale_factor(play_res_x, play_res_y, options)
    font_name = options.get('title_font', DEFAULT_TITLE_FONT)
    title_overrides = options.get('title_language_font_overrides')
    if title_overrides and isinstance(title_overrides, dict):
        sub_path = options.get('segment_subtitle_path') or options.get('subtitle_path') or ''
        if sub_path:
            base_name = os.path.basename(sub_path).lower()
            for sfx, f_override in title_overrides.items():
                if sfx and (sfx.lower() in base_name):
                    font_name = f_override
                    break
    try:
        font_size = float(options.get('title_font_size', DEFAULT_TITLE_FONT_SIZE)) * res_scale
    except (ValueError, TypeError):
        font_size = 48.0 * res_scale
    font_size = max(8.0, round(font_size, 1))
    bold_flag = "-1" if options.get('title_bold', DEFAULT_TITLE_BOLD) else "0"
    italic_flag = "-1" if options.get('title_italic', DEFAULT_TITLE_ITALIC) else "0"
    underline_flag = "-1" if options.get('title_underline', DEFAULT_TITLE_UNDERLINE) else "0"
    try:
        m_v_offset = float(options.get('title_margin_v', DEFAULT_TITLE_MARGIN_V)) * res_scale
        m_l = float(options.get('title_margin_l', DEFAULT_TITLE_MARGIN_L)) * res_scale
        m_r = float(options.get('title_margin_r', DEFAULT_TITLE_MARGIN_R)) * res_scale
    except (ValueError, TypeError):
        m_v_offset = 50.0 * res_scale
        m_l = 50.0 * res_scale
        m_r = 50.0 * res_scale
    margin_v = str(int(round(m_v_offset)))
    margin_l = str(int(round(m_l)))
    margin_r = str(int(round(m_r)))
    align_map = {"top": 8, "middle": 5, "bottom": 2, "seam": 2}
    alignment = align_map.get(options.get('title_alignment', 'top'), 8)
    seam_h_offset = options.get('title_seam_h_offset', DEFAULT_TITLE_SEAM_H_OFFSET)
    seam_v_offset = options.get('title_seam_v_offset', DEFAULT_TITLE_SEAM_V_OFFSET)
    title_reformat = bool(options.get('title_reformat', DEFAULT_TITLE_REFORMAT))
    title_preserve_breaks = bool(options.get('title_preserve_line_breaks', DEFAULT_TITLE_PRESERVE_LINE_BREAKS))
    try:
        title_max_lines = int(options.get('title_max_lines', DEFAULT_TITLE_MAX_LINES))
    except (ValueError, TypeError):
        title_max_lines = 0
    try:
        title_spacing = round(float(options.get('title_spacing', DEFAULT_TITLE_SPACING)) * res_scale, 2)
    except (ValueError, TypeError):
        title_spacing = 0.0
    try:
        line_spacing_offset = float(options.get('title_line_spacing', DEFAULT_TITLE_LINE_SPACING)) * res_scale
    except (ValueError, TypeError):
        line_spacing_offset = 0.0
    # === PATCH: HDR Title Color Pre-compensation ===
    _is_hdr = _should_precompensate_hdr_colors(options)

    fill_color_hex = options.get('title_fill_color', DEFAULT_TITLE_FILL_COLOR)
    if _is_hdr:
        fill_color_hex = srgb_hex_to_bt2020_pq_hex(fill_color_hex)

    outline_color_hex = options.get('title_outline_color', DEFAULT_TITLE_OUTLINE_COLOR)
    if _is_hdr:
        outline_color_hex = srgb_hex_to_bt2020_pq_hex(outline_color_hex)

    try:
        outline_width = round(float(options.get('title_outline_width', DEFAULT_TITLE_OUTLINE_WIDTH)) * res_scale, 2)
    except (ValueError, TypeError):
        outline_width = round(3.0 * res_scale, 2)

    shadow_color_hex = options.get('title_shadow_color', DEFAULT_TITLE_SHADOW_COLOR)
    if _is_hdr:
        shadow_color_hex = srgb_hex_to_bt2020_pq_hex(shadow_color_hex)

    try:
        shadow_offset_y = round(float(options.get('title_shadow_offset_y', DEFAULT_TITLE_SHADOW_OFFSET_Y)) * res_scale, 2)
    except (ValueError, TypeError):
        shadow_offset_y = round(3.0 * res_scale, 2)
    try:
        shadow_offset_x = round(float(options.get('title_shadow_offset_x', DEFAULT_TITLE_SHADOW_OFFSET_X)) * res_scale, 2)
    except (ValueError, TypeError):
        shadow_offset_x = round(float(DEFAULT_TITLE_SHADOW_OFFSET_X) * res_scale, 2)
    try:
        title_shadow_blur = round(float(options.get('title_shadow_blur', DEFAULT_TITLE_SHADOW_BLUR)) * res_scale, 2)
    except (ValueError, TypeError):
        title_shadow_blur = round(float(DEFAULT_TITLE_SHADOW_BLUR) * res_scale, 2)
    try:
        title_shadow_spread = round(float(options.get('title_shadow_spread', DEFAULT_TITLE_SHADOW_SPREAD)) * res_scale, 2)
    except (ValueError, TypeError):
        title_shadow_spread = round(float(DEFAULT_TITLE_SHADOW_SPREAD) * res_scale, 2)
    title_shadow_blur_mode = options.get('title_shadow_blur_mode', DEFAULT_TITLE_SHADOW_BLUR_MODE)
    title_border_style = str(options.get('title_border_style', DEFAULT_TITLE_BORDER_STYLE)).strip()
    if title_border_style not in ("1", "3"):
        title_border_style = "1"
    title_fill_alpha = _safe_alpha(options.get('title_fill_alpha', DEFAULT_TITLE_FILL_ALPHA))
    title_outline_alpha = _safe_alpha(options.get('title_outline_alpha', DEFAULT_TITLE_OUTLINE_ALPHA))
    title_shadow_alpha = _safe_alpha(options.get('title_shadow_alpha', DEFAULT_TITLE_SHADOW_ALPHA))
    title_blur_shadow_only = bool(options.get('title_shadow_blur_only', DEFAULT_TITLE_SHADOW_BLUR_ONLY))
    bg_enabled = options.get('title_bg_enabled', DEFAULT_TITLE_BG_ENABLED)
    bg_mode = options.get('title_bg_mode', DEFAULT_TITLE_BG_MODE)

    bg_color_hex = options.get('title_bg_color', DEFAULT_TITLE_BG_COLOR)
    if _is_hdr:
        bg_color_hex = srgb_hex_to_bt2020_pq_hex(bg_color_hex)

    try:
        bg_alpha_val = int(options.get('title_bg_alpha', DEFAULT_TITLE_BG_ALPHA))
    except (ValueError, TypeError):
        bg_alpha_val = 0
    try:
        bg_radius = float(options.get('title_bg_radius', DEFAULT_TITLE_BG_RADIUS)) * res_scale
    except (ValueError, TypeError):
        bg_radius = 16.0 * res_scale
    try:
        pad_x = float(options.get('title_bg_pad_x', DEFAULT_TITLE_BG_PAD_X)) * res_scale
    except (ValueError, TypeError):
        pad_x = 20.0 * res_scale
    try:
        pad_y = float(options.get('title_bg_pad_y', DEFAULT_TITLE_BG_PAD_Y)) * res_scale
    except (ValueError, TypeError):
        pad_y = 10.0 * res_scale

    def time_to_ass(time_str):
        parts = time_str.split(':')
        if len(parts) == 3:
            h = int(parts[0]); m = int(parts[1])
            s_parts = parts[2].split('.')
            s = int(s_parts[0])
            cs = int(s_parts[1][:2]) if len(s_parts) > 1 else 0
            return f"{h}:{m:02d}:{s:02d}.{cs:02d}"
        return "0:00:00.00"

    start_ass = time_to_ass(options.get('title_start_time', DEFAULT_TITLE_START_TIME))
    end_ass = time_to_ass(options.get('title_end_time', DEFAULT_TITLE_END_TIME))
    style_title = (
        f"Style: __VID_TITLE__,{font_name},{int(round(font_size))},"
        f"{hex_to_libass_color(fill_color_hex)},&HFF000000,"
        f"{hex_to_libass_color(outline_color_hex)},"
        f"{hex_to_libass_color(shadow_color_hex)},"
        f"{bold_flag},{italic_flag},{underline_flag},0,100,100,{title_spacing},0,{title_border_style},"
        f"{outline_width},{shadow_offset_y},{alignment},{margin_l},{margin_r},{margin_v},1"
    )
    bg_style = (
        f"Style: __VID_TITLE_BG__,{font_name},{int(round(font_size))},"
        f"&H00000000,&HFF000000,&HFF000000,&HFF000000,"
        f"0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1"
    )
    header = f"""[Script Info]
Title: Title Burn Overlay
ScriptType: v4.00+
WrapStyle: 2
PlayResX: {play_res_x}
PlayResY: {play_res_y}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{style_title}
{bg_style}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    cx = (m_l + (play_res_x - m_r)) / 2.0
    align_mode = options.get("title_alignment", "top")
    raw_lines = [l.strip() for l in re.split(r'\r?\n|\\N', title_text) if l.strip()]
    if not raw_lines:
        raw_lines = [title_text.strip()] if title_text.strip() else [""]
    if title_reformat:
        if not title_preserve_breaks:
            single = ' '.join(' '.join(raw_lines).split())
            raw_lines = [single] if single else [""]
    available_width = play_res_x - m_l - m_r
    try:
        user_wrap_limit = int(options.get('title_wrap_limit', DEFAULT_TITLE_WRAP_LIMIT))
    except (ValueError, TypeError):
        user_wrap_limit = 0
    is_bold = options.get('title_bold', DEFAULT_TITLE_BOLD)
    is_italic = options.get('title_italic', DEFAULT_TITLE_ITALIC)
    wrapped_raw_lines = []
    for line in raw_lines:
        if user_wrap_limit > 0:
            wrapped = smart_wrap_text(line, limit=user_wrap_limit)
            if wrapped:
                for w in wrapped:
                    w_clean = w.strip()
                    if w_clean:
                        wrapped_raw_lines.append(w_clean)
            else:
                if line.strip():
                    wrapped_raw_lines.append(line.strip())
        else:
            tokens = []
            curr = ""
            for char in line:
                if char == ' ' or get_char_width(char) == 2:
                    if curr:
                        tokens.append(curr)
                    tokens.append(char)
                    curr = ""
                else:
                    curr += char
            if curr:
                tokens.append(curr)
            current_line = ""
            for token in tokens:
                if not current_line and token == ' ':
                    continue
                test_line = current_line + token
                widths, _ = measure_text_lines([test_line], font_name, font_size,
                                               is_bold=is_bold, is_italic=is_italic)
                test_width = widths[0] if widths else 0
                if test_width > available_width and current_line:
                    wrapped_raw_lines.append(current_line.strip())
                    current_line = token if token != ' ' else ""
                else:
                    current_line = test_line
            if current_line.strip():
                wrapped_raw_lines.append(current_line.strip())
    if not wrapped_raw_lines:
        wrapped_raw_lines = [""]
    raw_lines = wrapped_raw_lines
    if title_max_lines > 0 and len(raw_lines) > title_max_lines:
        raw_lines = raw_lines[:title_max_lines]
        raw_lines[-1] = raw_lines[-1].rstrip() + "..."
    num_lines = len(raw_lines)
    widths, line_h = measure_text_lines(raw_lines, font_name, font_size,
                                        is_bold=options.get('title_bold', DEFAULT_TITLE_BOLD),
                                        is_italic=options.get('title_italic', DEFAULT_TITLE_ITALIC))
    eff_widths = [w + (outline_width * 2) for w in widths]
    eff_line_h = line_h + (outline_width * 2)
    line_spacing = max(eff_line_h, int(round(font_size * 1.25)))
    if bg_enabled and bg_mode == "pill":
        line_spacing = max(line_spacing, eff_line_h + (pad_y * 2) + (4.0 * res_scale))
    line_spacing += line_spacing_offset
    total_h = ((num_lines - 1) * line_spacing) + eff_line_h
    if align_mode == "seam" and ("calculated_pos" in options or "seam_pos" in options):
        x, y = options.get("calculated_pos") or options.get("seam_pos")
        try:
            ho = float(seam_h_offset) * res_scale
            vo = float(seam_v_offset) * res_scale
        except (ValueError, TypeError):
            ho = 0.0
            vo = 0.0
        cx = x + ho
        block_top = (y - vo) - (total_h / 2.0)
    elif align_mode == "top":
        block_top = m_v_offset
    elif align_mode == "middle":
        block_top = (play_res_y / 2.0) + m_v_offset - (total_h / 2.0)
    else:
        block_top = (play_res_y - m_v_offset) - total_h
    line_cy_list = [block_top + (eff_line_h / 2.0) + (i * line_spacing) for i in range(num_lines)]
    dialogue_lines = []
    if bg_enabled:
        color_tag = f"\\1c{hex_to_libass_color(bg_color_hex)}\\1a&H{bg_alpha_val:02X}"
        if bg_mode == "box":
            max_w = max(eff_widths) if eff_widths else 100.0
            path = generate_ass_rounded_rect(cx - (max_w/2.0) - pad_x, block_top - pad_y,
                                             cx + (max_w/2.0) + pad_x, block_top + total_h + pad_y, bg_radius)
            dialogue_lines.append(
                f"Dialogue: 3,{start_ass},{end_ass},__VID_TITLE_BG__,,0,0,0,,{{\\an7\\pos(0,0){color_tag}\\p1}}{path}")
        else:
            for line_w, line_cy in zip(eff_widths, line_cy_list):
                path = generate_ass_rounded_rect(cx - (line_w/2.0) - pad_x,
                                                 line_cy - (eff_line_h/2.0) - pad_y,
                                                 cx + (line_w/2.0) + pad_x,
                                                 line_cy + (eff_line_h/2.0) + pad_y, bg_radius)
                dialogue_lines.append(
                    f"Dialogue: 3,{start_ass},{end_ass},__VID_TITLE_BG__,,0,0,0,,{{\\an7\\pos(0,0){color_tag}\\p1}}{path}")
    for line_str, line_cy in zip(raw_lines, line_cy_list):
        line_escaped = line_str.replace("{", "\\{").replace("}", "\\}")
        # Layers: 3 = title background, 4 = (blurred) shadow, 5 = text.
        # Subtitle uses layers 0 (bg), 1 (shadow), 2 (text), so title always stays on top.
        dialogue_lines.extend(build_ass_text_events(
            4, start_ass, end_ass, "__VID_TITLE__", line_escaped,
            fill_alpha=title_fill_alpha, outline_alpha=title_outline_alpha,
            shadow_alpha=title_shadow_alpha, shadow_x=shadow_offset_x, shadow_y=shadow_offset_y,
            shadow_blur=title_shadow_blur, blur_shadow_only=title_blur_shadow_only,
            pre_tags=f"\\an5\\pos({cx:.1f},{line_cy:.1f})",
            shadow_spread=title_shadow_spread, blur_mode=title_shadow_blur_mode,
            outline_width=outline_width, border_style=title_border_style))
    full_ass_content = header + "\n".join(dialogue_lines) + "\n"
    filename = f"vid_temp_title_{int(time.time() * 1000)}.ass"
    filepath = os.path.join(get_temp_work_dir(), filename)
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(full_ass_content)
        register_temp_file(filepath)
        return filepath
    except Exception as e:
        print(f"[ERROR] Could not create temporary title ASS file: {e}")
        return None


def positive_rate(value):
    try:
        rate = Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        return None
    return rate if rate > 0 else None


def job_frame_rate(options, info):
    if options.get("_cfr_rate"):
        return options["_cfr_rate"]
    if options.get("fruc"):
        rate = positive_rate(options.get("fruc_fps", DEFAULT_FRUC_FPS))
        if rate is None:
            raise VideoProcessingError("Frame interpolation requires a positive target FPS.")
        return str(rate)
    return info["frame_rate_ratio"]


def cadence_error(path, rate, time_base):
    """Check presentation order, including B-frames and container tick rounding."""
    period = 1 / (Fraction(rate) * Fraction(time_base))
    cmd = [FFPROBE_CMD, "-v", "error", "-select_streams", "v:0", "-show_packets",
           "-show_entries", "packet=pts,duration", "-of", "compact", path]
    # Probe packets without decoding. Long files can exceed safe_ffprobe's
    # metadata-only timeout. Read incrementally to avoid buffering probe text.
    pts = []
    last_pts = None
    last_duration = 0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env=env) as probe:
        for line in probe.stdout:
            if not line.startswith("packet|"):
                continue
            fields = dict(part.split("=", 1) for part in line.rstrip().split("|") if "=" in part)
            try:
                timestamp = int(fields["pts"])
            except (KeyError, ValueError):
                probe.kill()
                return "video packet has no presentation timestamp"
            pts.append(timestamp)
            if last_pts is None or timestamp > last_pts:
                last_pts = timestamp
                duration = fields.get("duration", "")
                last_duration = int(duration) if duration.isdigit() else 0
        if probe.wait():
            raise VideoProcessingError(f"Could not read video packet timestamps from {path}")
    if not pts:
        return "video has no timestamped frames"
    pts.sort()
    for i, timestamp in enumerate(pts):
        error = (timestamp - pts[0]) * period.denominator - i * period.numerator
        if abs(error) >= period.denominator or (i and timestamp == pts[i - 1]):
            return f"frame {i + 1} has PTS {timestamp}, off the {rate} fps cadence"
    if last_duration > period + 1:
        return f"last frame duration exceeds the {rate} fps interval"
    return None


def get_video_info(file_path):
    cmd = [FFPROBE_CMD, "-v", "error", "-select_streams", "v:0", "-show_entries",
           "stream=pix_fmt,r_frame_rate,avg_frame_rate,time_base,height,width,color_space,color_transfer,color_primaries,codec_name,codec_tag_string,field_order,side_data_list",
           "-of", "json", file_path]
    try:
        result = safe_ffprobe(cmd, "video info extraction")
        data = json.loads(result.stdout)["streams"][0]
        pix_fmt = data.get("pix_fmt", "yuv420p")
        bit_depth = 10 if (pix_fmt in ["yuv420p10le", "p010le", "yuv422p10le", "yuv444p10le"]
                           or any(b in pix_fmt for b in ("10", "12", "16"))) else 8
        nominal = positive_rate(data.get("r_frame_rate"))
        average = positive_rate(data.get("avg_frame_rate"))
        # VFR containers sometimes report the timestamp clock as their base FPS.
        if nominal and average and nominal > 240 and nominal > 4 * average:
            nominal = None
        rate = nominal or average or Fraction(30)
        framerate = float(rate)
        height = int(data.get("height", 1080))
        width = int(data.get("width", 1920))
        color_space = data.get("color_space", "").lower()
        color_transfer = data.get("color_transfer", "").lower()
        color_primaries = data.get("color_primaries", "").lower()
        codec_name = data.get("codec_name", "h264")
        codec_tag = data.get("codec_tag_string", "").lower()
        side_data = data.get("side_data_list") or []
        sd_types = [str(sd.get("side_data_type", "")) for sd in side_data if isinstance(sd, dict) and sd.get("side_data_type")]
        has_hdr_side_data = any(
            any(k in sdt.lower() for k in ("dovi", "dolby vision", "mastering display", "content light level"))
            for sdt in sd_types
        )
        is_dovi_tag = codec_tag in ("dvhe", "dvh1", "dav1", "dva1") or color_space == "ipt_c2"
        hdr_reasons = []
        if color_transfer in ["smpte2084", "arib-std-b67"]:
            hdr_reasons.append(f"color_transfer={color_transfer}")
        if color_primaries == "bt2020":
            hdr_reasons.append("color_primaries=bt2020")
        if color_space in ["bt2020nc", "bt2020c"]:
            hdr_reasons.append(f"color_space={color_space}")
        if is_dovi_tag:
            hdr_reasons.append(f"dovi({codec_tag or color_space})")
        if has_hdr_side_data:
            hdr_reasons.append(f"side_data({', '.join(sd_types)})")
        is_hdr = bool(hdr_reasons)
        if codec_tag == "av01" or "av1" in codec_name.lower():
            codec_name = "av1"
        field_order = (data.get("field_order") or "progressive").lower()
        is_interlaced = field_order in ("tt", "bb", "tb", "bt")
        return {"frame_rate_ratio": str(rate), "time_base": data.get("time_base"),
                "bit_depth": bit_depth, "framerate": framerate, "height": height, "width": width,
                "is_hdr": is_hdr, "codec_name": codec_name, "is_interlaced": is_interlaced,
                "field_order": field_order, "color_transfer": color_transfer,
                "color_primaries": color_primaries, "color_space": color_space,
                "codec_tag": codec_tag, "pix_fmt": pix_fmt,
                "side_data_types": sd_types, "hdr_reasons": hdr_reasons}
    except Exception as e:
        print(f"[WARN] Could not get video info for {file_path}, using defaults: {e}")
        return {"frame_rate_ratio": "30", "time_base": None, "bit_depth": 8, "framerate": 30.0, "height": 1080, "width": 1920,
                "is_hdr": False, "codec_name": "h264", "is_interlaced": False,
                "field_order": "progressive", "color_transfer": "",
                "color_primaries": "", "color_space": "", "codec_tag": "",
                "pix_fmt": "yuv420p", "side_data_types": [], "hdr_reasons": []}


def compute_original_target_resolution(res_key, info):
    if not res_key:
        return info["width"], info["height"]
    res_key_norm = res_key.lower()
    if res_key_norm == "original":
        return info["width"], info["height"]
    # v8.58 SHORT-SIDE-ANCHORED RESOLUTION
    # "Xp" means X lines on the SHORT side of the frame, whichever axis
    # that falls on. For a landscape source the short side is the
    # height, so "4320p" targets 4320 tall and the width is derived
    # from the source aspect. Portrait sources anchor on width.
    #
    # This replaces the old width-first interpretation, which computed
    # 4:3 4320p as 7680x5760 -- over the NVVFX SuperRes output ceiling.
    # The new math yields 5760x4320 for that case, which fits.
    short_side_map = {"144p": 144, "240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "2160p": 2160, "4320p": 4320,
                      "hd": 1080, "4k": 2160, "8k": 4320}
    target_short = short_side_map.get(res_key_norm)
    if not target_short:
        return None, None
    src_w = int(info["width"])
    src_h = int(info["height"])
    if src_w <= 0 or src_h <= 0:
        return None, None
    if src_w >= src_h:
        # Landscape: short side is the height.
        target_h = target_short
        target_w = int(round(target_h * src_w / src_h))
    else:
        # Portrait: short side is the width.
        target_w = target_short
        target_h = int(round(target_w * src_h / src_w))
    return (target_w // 2) * 2, (target_h // 2) * 2


def get_audio_stream_info(file_path):
    cmd = [FFPROBE_CMD, "-v", "error", "-select_streams", "a", "-show_entries",
           "stream=index,channels,channel_layout,codec_name", "-of", "json", file_path]
    try:
        result = safe_ffprobe(cmd, "audio stream info extraction")
        return json.loads(result.stdout).get("streams", [])
    except Exception as e:
        print(f"[WARN] Could not get detailed audio stream info for {file_path}: {e}")
        return []


def get_subtitle_stream_info(file_path):
    cmd = [FFPROBE_CMD, "-v", "error", "-select_streams", "s", "-show_entries",
           "stream=index,codec_name:stream_tags=title,language", "-of", "json", file_path]
    try:
        result = safe_ffprobe(cmd, "subtitle stream info extraction")
        return json.loads(result.stdout).get("streams", [])
    except Exception as e:
        print(f"[WARN] Could not get embedded subtitle info for {file_path}: {e}")
        return []


def get_video_chapters(file_path):
    cmd = [FFPROBE_CMD, "-v", "error", "-show_chapters", "-print_format", "json", file_path]
    try:
        result = safe_ffprobe(cmd, "chapter extraction")
        data = json.loads(result.stdout)
        chapters = []
        for i, ch in enumerate(data.get("chapters", [])):
            start = float(ch.get("start_time", 0))
            end = float(ch.get("end_time", 0))
            tags = ch.get("tags", {})
            title = tags.get("title", "").strip() or f"Chapter {i + 1}"
            chapters.append({"start_time": start, "end_time": end, "title": title})
        return chapters
    except Exception as e:
        print(f"[WARN] Could not extract chapters for {file_path}: {e}")
        return []


def extract_embedded_subtitle(video_path, subtitle_index, temp_dir=None):
    temp_subtitle_path = ""
    try:
        fd, temp_subtitle_path = tempfile.mkstemp(
            suffix=".srt", prefix="vid_temp_sub_extract_",
            dir=temp_dir if temp_dir and os.path.isdir(temp_dir) else None)
        os.close(fd)
        register_temp_file(temp_subtitle_path)
        cmd = [FFMPEG_CMD, '-y', '-hide_banner', '-i', video_path,
               '-map', f'0:s:{subtitle_index}', '-c:s', 'srt', temp_subtitle_path]
        print(f"[INFO] Extracting embedded subtitle stream {subtitle_index}...")
        subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30, env=env)
        if os.path.exists(temp_subtitle_path) and os.path.getsize(temp_subtitle_path) > 0:
            return temp_subtitle_path
        cleanup_single_temp_file(temp_subtitle_path)
        return None
    except Exception:
        cleanup_single_temp_file(temp_subtitle_path)
        return None


def split_srt_file(srt_file_path, output_path, chapter_start_sec, chapter_end_sec):
    try:
        with open(srt_file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
    except Exception as e:
        print(f"[ERROR] Could not read SRT {srt_file_path}: {e}")
        return False

    def parse_srt_time(t_str):
        h, m, s_ms = t_str.strip().split(':')
        s, ms = s_ms.replace('.', ',').split(',')
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, '0')[:3]) / 1000.0

    def format_srt_time(sec):
        sec = max(0, sec)
        h = int(sec // 3600); m = int((sec % 3600) // 60); s = int(sec % 60)
        ms = int(round((sec % 1) * 1000))
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    blocks = content.strip().split('\n\n')
    new_blocks = []
    idx = 1
    end_limit = chapter_end_sec if chapter_end_sec is not None else float('inf')
    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) >= 3 and ' --> ' in lines[1]:
            start_str, end_str = lines[1].split(' --> ')
            try:
                start_sec = parse_srt_time(start_str)
                end_sec = parse_srt_time(end_str)
                if start_sec >= end_limit or end_sec <= chapter_start_sec:
                    continue
                new_start = max(0, start_sec - chapter_start_sec)
                chapter_dur = end_limit - chapter_start_sec
                new_end = (min(end_sec - chapter_start_sec, chapter_dur)
                           if chapter_dur != float('inf') else (end_sec - chapter_start_sec))
                if new_start >= new_end:
                    continue
                new_blocks.append(
                    f"{idx}\n{format_srt_time(new_start)} --> {format_srt_time(new_end)}\n"
                    + '\n'.join(lines[2:]))
                idx += 1
            except Exception as e:
                debug_print(f"Skipping block due to parse error: {e}")
    if not new_blocks:
        return False
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("\n\n".join(new_blocks) + "\n\n")
        return True
    except Exception as e:
        print(f"[ERROR] Could not write split SRT {output_path}: {e}")
        return False


def get_bitrate(output_resolution_key, framerate, is_hdr, source_height=None, source_width=None):
    BITRATES = {
        "SDR_NORMAL_FPS": {"144p": 200, "240p": 400, "360p": 750, "480p": 1500, "720p": 5000, "1080p": 8000, "2160p": 45000, "4320p": 160000},
        "SDR_HIGH_FPS":   {"144p": 300, "240p": 600, "360p": 1100, "480p": 2250, "720p": 7500, "1080p": 12000, "2160p": 68000, "4320p": 240000},
        "HDR_NORMAL_FPS": {"144p": 250, "240p": 500, "360p": 900, "480p": 1800, "720p": 6500, "1080p": 10000, "2160p": 56000, "4320p": 200000},
        "HDR_HIGH_FPS":   {"144p": 400, "240p": 750, "360p": 1350, "480p": 2700, "720p": 9500, "1080p": 15000, "2160p": 85000, "4320p": 300000},
    }
    fps_category = "HIGH_FPS" if framerate > 40 else "NORMAL_FPS"
    dr_category = "HDR" if is_hdr else "SDR"
    key = f"{dr_category}_{fps_category}"
    res_map = {"mobile": "720p", "hd": "1080p", "4k": "2160p", "8k": "4320p", "original": "original"}
    key_raw = output_resolution_key.lower() if isinstance(output_resolution_key, str) else output_resolution_key
    mapped_key = res_map.get(key_raw, key_raw)
    if mapped_key == "original":
        if source_height:
            if source_height <= 144:
                mapped_key = "144p"
            elif source_height <= 240:
                mapped_key = "240p"
            elif source_height <= 360:
                mapped_key = "360p"
            elif source_height <= 480:
                mapped_key = "480p"
            elif source_height <= 720:
                mapped_key = "720p"
            elif source_height <= 1080:
                mapped_key = "1080p"
            elif source_height <= 2160:
                mapped_key = "2160p"
            else:
                mapped_key = "4320p"
        else:
            mapped_key = "1080p"
    return BITRATES.get(key, {}).get(mapped_key, BITRATES["SDR_NORMAL_FPS"]["1080p"])


def _hybrid_sources_swapped(options, orientation=None):
    """Swap only video routing for dual-source hybrid jobs."""
    return ((orientation or options.get("orientation")) == "hybrid-duo (dual source)"
            and bool(options.get("hybrid_swap_sources", DEFAULT_HYBRID_SWAP_SOURCES)))


def get_job_hash(job_options, extra_data=""):
    keys_to_hash = [
        "mandatory-cfr-v1",
        job_options.get('manual_bitrate', ''),
        str(job_options.get('override_bitrate', False)),
        job_options.get('orientation', ''),
        job_options.get('resolution', ''),
        job_options.get('output_format', ''),
        str(job_options.get('burn_subtitles', False)),
        str(job_options.get('add_blank_end', DEFAULT_ADD_BLANK_END)),
        str(job_options.get('blank_end_duration', DEFAULT_BLANK_END_DURATION)),
        job_options.get('horizontal_aspect', ''),
        job_options.get('vertical_aspect', ''),
        job_options.get('aspect_mode', ''),
        job_options.get('fruc', False),
        job_options.get('fruc_fps', ''),
        str(job_options.get('render_by_chapters', False)),
        str(job_options.get('split_subtitles_by_chapter', False)),
        str(job_options.get('use_dynaudnorm', False)),
        job_options.get('dyn_frame_len', ''),
        job_options.get('dyn_gauss_win', ''),
        job_options.get('dyn_peak', ''),
        job_options.get('dyn_max_gain', ''),
        str(job_options.get('use_loudness_war', False)),
        job_options.get('comp_threshold', ''),
        job_options.get('comp_ratio', ''),
        job_options.get('comp_attack', ''),
        job_options.get('comp_release', ''),
        job_options.get('comp_makeup', ''),
        job_options.get('limit_limit', ''),
        str(job_options.get('measure_loudness', False)),
        # === v8.25 ===
        str(job_options.get('loudness_apply_mono', True)),
        str(job_options.get('loudness_apply_stereo', True)),
        str(job_options.get('loudness_apply_surround_51', True)),
        str(job_options.get('loudness_apply_eclipsa', True)),
        str(job_options.get('normalize_audio', False)),
        job_options.get('sofa_file', ''),
        job_options.get('sofa_gain', DEFAULT_SOFA_GAIN),
        str(job_options.get('sofa_normalize', DEFAULT_SOFA_NORMALIZE)),
        str(job_options.get('sofa_limiter', DEFAULT_SOFA_LIMITER)),
        job_options.get('sofa_limiter_limit', DEFAULT_SOFA_LIMITER_LIMIT),
        job_options.get('sofa_speakers', ''),
        job_options.get('subtitle_alignment', ''),
        job_options.get('subtitle_pipeline', DEFAULT_SUBTITLE_PIPELINE),
        job_options.get('hybrid_top_aspect', ''),
        job_options.get('hybrid_top_path', ''),
        job_options.get('hybrid_top_mode', DEFAULT_HYBRID_TOP_MODE),
        job_options.get('hybrid_top_offset_x', DEFAULT_HYBRID_TOP_OFFSET_X),
        job_options.get('hybrid_top_offset_y', DEFAULT_HYBRID_TOP_OFFSET_Y),
        job_options.get('hybrid_block_offset_units', DEFAULT_HYBRID_BLOCK_OFFSET_UNITS),
        job_options.get('hybrid_top_zoom', DEFAULT_HYBRID_TOP_ZOOM),
        job_options.get('hybrid_top_pad_color', DEFAULT_HYBRID_TOP_PAD_COLOR),
        job_options.get('hybrid_bottom_aspect', ''),
        job_options.get('hybrid_bottom_path', ''),
        job_options.get('hybrid_bottom_mode', DEFAULT_HYBRID_BOTTOM_MODE),
        job_options.get('hybrid_bottom_offset_x', DEFAULT_HYBRID_BOTTOM_OFFSET_X),
        job_options.get('hybrid_bottom_offset_y', DEFAULT_HYBRID_BOTTOM_OFFSET_Y),
        job_options.get('hybrid_bottom_zoom', DEFAULT_HYBRID_BOTTOM_ZOOM),
        job_options.get('hybrid_bottom_pad_color', DEFAULT_HYBRID_BOTTOM_PAD_COLOR),
        job_options.get('video_offset_units', DEFAULT_VIDEO_OFFSET_UNITS),
        str(job_options.get('hybrid_composite_pad', DEFAULT_HYBRID_COMPOSITE_PAD)),
        job_options.get('hybrid_composite_pad_color', DEFAULT_HYBRID_COMPOSITE_PAD_COLOR),
        job_options.get('hybrid_composite_pad_anchor', DEFAULT_HYBRID_COMPOSITE_PAD_ANCHOR),
        job_options.get('hybrid_composite_offset_x', DEFAULT_HYBRID_COMPOSITE_OFFSET_X),
        job_options.get('hybrid_composite_offset_y', DEFAULT_HYBRID_COMPOSITE_OFFSET_Y),
        job_options.get('hybrid_composite_offset_units', DEFAULT_HYBRID_COMPOSITE_OFFSET_UNITS),
        job_options.get('hybrid_layout', ''),
        job_options.get('ambient_engine', DEFAULT_AMBIENT_ENGINE),
        job_options.get('subtitle_font', ''),
        job_options.get('subtitle_font_size', ''),
        job_options.get('outline_width', ''),
        job_options.get('shadow_offset_x', ''),
        job_options.get('shadow_offset_y', ''),
        job_options.get('shadow_blur', ''),
        job_options.get('shadow_blur_only', DEFAULT_SHADOW_BLUR_ONLY),
        job_options.get('shadow_spread', DEFAULT_SHADOW_SPREAD),
        job_options.get('shadow_blur_mode', DEFAULT_SHADOW_BLUR_MODE),
        job_options.get('subtitle_border_style', DEFAULT_SUBTITLE_BORDER_STYLE),
        job_options.get('subtitle_spacing', DEFAULT_SUBTITLE_SPACING),
        job_options.get('subtitle_line_spacing', DEFAULT_SUBTITLE_LINE_SPACING),
        str(job_options.get('subtitle_bg_enabled', DEFAULT_SUBTITLE_BG_ENABLED)),
        job_options.get('subtitle_bg_mode', DEFAULT_SUBTITLE_BG_MODE),
        job_options.get('subtitle_bg_color', DEFAULT_SUBTITLE_BG_COLOR),
        str(job_options.get('subtitle_bg_alpha', DEFAULT_SUBTITLE_BG_ALPHA)),
        job_options.get('subtitle_bg_radius', DEFAULT_SUBTITLE_BG_RADIUS),
        job_options.get('subtitle_bg_pad_x', DEFAULT_SUBTITLE_BG_PAD_X),
        job_options.get('subtitle_bg_pad_y', DEFAULT_SUBTITLE_BG_PAD_Y),
        job_options.get('nvencc_subburn_shaping', DEFAULT_NVENCC_SUBBURN_SHAPING),
        job_options.get('nvencc_subburn_brightness', DEFAULT_NVENCC_SUBBURN_BRIGHTNESS),
        job_options.get('nvencc_subburn_contrast', DEFAULT_NVENCC_SUBBURN_CONTRAST),
        job_options.get('nvencc_subburn_transparency', DEFAULT_NVENCC_SUBBURN_TRANSPARENCY),
        job_options.get('nvencc_subburn_ts_offset', DEFAULT_NVENCC_SUBBURN_TS_OFFSET),
        job_options.get('wrap_limit', ''),
        job_options.get('subtitle_max_lines', ''),
        job_options.get('subtitle_margin_l', ''),
        job_options.get('subtitle_margin_r', ''),
        job_options.get('audio_mono', False),
        job_options.get('audio_stereo_downmix', False),
        job_options.get('audio_stereo_sofalizer', False),
        job_options.get('audio_surround_51', False),
        job_options.get('audio_passthrough', False),
        job_options.get('audio_delivery_target', DEFAULT_DELIVERY_TARGET),
        str(job_options.get('use_sharpening', False)),
        job_options.get('sharpening_algo', ''),
        job_options.get('sharpening_strength', ''),
        str(job_options.get('title_burn_enabled', False)),
        job_options.get('title_json_suffix', ''),
        str(job_options.get('title_remove_hashtags', DEFAULT_TITLE_REMOVE_HASHTAGS)),
        str(job_options.get('title_enable_emoji', DEFAULT_TITLE_ENABLE_EMOJI)),
        job_options.get('title_override_text', ''),
        job_options.get('title_fallback_text', ''),
        job_options.get('title_start_time', ''),
        job_options.get('title_end_time', ''),
        job_options.get('title_font', ''),
        job_options.get('title_font_size', ''),
        job_options.get('title_spacing', ''),
        job_options.get('title_line_spacing', ''),
        job_options.get('title_wrap_limit', ''),
        str(job_options.get('title_bold', False)),
        str(job_options.get('title_italic', False)),
        str(job_options.get('title_underline', False)),
        job_options.get('title_alignment', ''),
        job_options.get('title_seam_h_offset', DEFAULT_TITLE_SEAM_H_OFFSET),
        job_options.get('title_seam_v_offset', DEFAULT_TITLE_SEAM_V_OFFSET),
        str(job_options.get('title_reformat', DEFAULT_TITLE_REFORMAT)),
        job_options.get('title_max_lines', DEFAULT_TITLE_MAX_LINES),
        str(job_options.get('title_preserve_line_breaks', DEFAULT_TITLE_PRESERVE_LINE_BREAKS)),
        str(job_options.get('title_check_font_compatibility', DEFAULT_TITLE_CHECK_FONT_COMPATIBILITY)),
        job_options.get('title_margin_v', ''),
        job_options.get('title_margin_l', ''),
        job_options.get('title_margin_r', ''),
        job_options.get('title_fill_color', ''),
        str(job_options.get('title_fill_alpha', 0)),
        job_options.get('title_outline_color', ''),
        str(job_options.get('title_outline_alpha', 0)),
        job_options.get('title_outline_width', ''),
        job_options.get('title_shadow_color', ''),
        str(job_options.get('title_shadow_alpha', 0)),
        job_options.get('title_shadow_offset_x', ''),
        job_options.get('title_shadow_offset_y', ''),
        job_options.get('title_shadow_blur', ''),
        job_options.get('title_shadow_blur_only', DEFAULT_TITLE_SHADOW_BLUR_ONLY),
        job_options.get('title_shadow_spread', DEFAULT_TITLE_SHADOW_SPREAD),
        job_options.get('title_shadow_blur_mode', DEFAULT_TITLE_SHADOW_BLUR_MODE),
        job_options.get('title_border_style', DEFAULT_TITLE_BORDER_STYLE),
        job_options.get('title_pipeline', DEFAULT_TITLE_PIPELINE),
        str(job_options.get('title_bg_enabled', False)),
        job_options.get('title_bg_mode', ''),
        job_options.get('title_bg_color', ''),
        str(job_options.get('title_bg_alpha', 0)),
        job_options.get('title_bg_radius', ''),
        job_options.get('title_bg_pad_x', ''),
        job_options.get('title_bg_pad_y', ''),
        job_options.get('encoder_family', ''),
        job_options.get('cpu_x264_preset', ''),
        job_options.get('cpu_x265_preset', ''),
        job_options.get('cpu_svtav1_preset', ''),
        job_options.get('cpu_crf', ''),
        _normalize_chroma_code(job_options.get('chroma_subsampling', '420')),
        job_options.get('color_preset_sdr', ''),
        job_options.get('color_preset_hdr', ''),
        job_options.get('hdr_master_display', ''),
        job_options.get('hdr_max_cll', ''),
        job_options.get('dovi_mastering_id', ''),
        job_options.get('dovi_analysis_tuning', ''),
        str(job_options.get('dovi_keep_xml', True)),
        str(job_options.get('sdr_to_hdr', False)),
        job_options.get('sdr_to_hdr_working_res', ''),
        str(job_options.get('nvenc_intermediate_all_i', DEFAULT_NVENC_INTERMEDIATE_ALL_I)),
        str(job_options.get('hdr_to_sdr_lut', DEFAULT_HDR_TO_SDR_LUT)),
        str(job_options.get('hdr_embed_lut', DEFAULT_HDR_EMBED_LUT)),
        job_options.get('hdr_lut_file', '') if job_options.get('output_format') == 'hdr' else '',
        job_options.get('lut_file', '') if job_options.get('output_format') == 'sdr' else '',
        # === v8.59 ===
        str(job_options.get('multi_stage_superres', DEFAULT_MULTI_STAGE_SUPERRES)),
        str(job_options.get('nvenc_superres_strength', DEFAULT_NVENC_SUPERRES_STRENGTH)),
        str(job_options.get('stage1_upscale_algo', DEFAULT_STAGE_UPSCALE_ALGO)),
        str(job_options.get('stage1_upscale_level', DEFAULT_STAGE_UPSCALE_LEVEL)),
        str(job_options.get('stage1_upscale_strength', DEFAULT_STAGE_UPSCALE_STRENGTH)),
        str(job_options.get('stage2_upscale_algo', DEFAULT_STAGE_UPSCALE_ALGO)),
        str(job_options.get('stage2_upscale_level', DEFAULT_STAGE_UPSCALE_LEVEL)),
        str(job_options.get('stage2_upscale_strength', DEFAULT_STAGE_UPSCALE_STRENGTH)),
        # === v8.72 ===
        job_options.get('merged_aspect', ''),
    ]
    # Keep legacy hashes byte-for-byte unchanged for every unswapped job.
    if _hybrid_sources_swapped(job_options):
        keys_to_hash.append("hybrid_swap_sources=True")
    hash_str = "|".join(str(k) for k in keys_to_hash)
    if extra_data:
        hash_str += f"|{extra_data}"
    return hashlib.md5(hash_str.encode()).hexdigest()[:8]


def _build_safe_output_base_chunk(output_dir, base_name_without_hash, ch_job_hash,
                                  options, chapter_idx=None, safe_ch_title=""):
    """Build an output filename stem that stays within NTFS (255-char component)
    and Windows MAX_PATH (258-char safe ceiling) limits, including derived
    sibling suffixes (_raw_pre_lut.mkv, .dolbyvision_metadata.xml, .srt).
    """
    if options.get("output_format") == "dolby_vision":
        reserved_ext_len = 25  # len(".dolbyvision_metadata.xml")
    elif _should_embed_hdr_lut(options):
        reserved_ext_len = 16  # len("_raw_pre_lut.mkv")
    else:
        reserved_ext_len = 4   # len(".mp4") / len(".mkv") / len(".srt")

    max_base_for_name = 255 - reserved_ext_len
    if os.name == "nt":
        dir_prefix_len = len(os.path.join(os.path.abspath(output_dir), ""))
        max_base_for_path = max(1, 258 - dir_prefix_len - reserved_ext_len)
        max_base_len = min(max_base_for_name, max_base_for_path)
    else:
        max_base_len = max_base_for_name

    if chapter_idx is not None:
        ch_num = f"{chapter_idx + 1:02d}"
        ch_part = f"{ch_num}_{safe_ch_title}" if safe_ch_title else ch_num
        full_stem = f"{base_name_without_hash}_{ch_part}_{ch_job_hash}"
        if len(full_stem) <= max_base_len:
            return full_stem
        # Preserve chapter number, job hash, and base prefix while clamping
        # long chapter titles (or base name if output_dir is very deep).
        fixed_no_title = len(ch_num) + len(ch_job_hash) + 2
        if max_base_len <= fixed_no_title + 1:
            return f"{ch_num}_{ch_job_hash}"[:max_base_len]
        min_base_keep = min(len(base_name_without_hash), 16)
        avail_after_min_base = max_base_len - min_base_keep - fixed_no_title - 1
        title_reserve = min(len(safe_ch_title), 32, max(0, avail_after_min_base))
        title_sep = 1 if title_reserve > 0 else 0
        base_budget = max_base_len - fixed_no_title - title_sep - title_reserve
        trimmed_base = (base_name_without_hash[:base_budget].rstrip("._- ")
                        or base_name_without_hash[:base_budget])
        remaining_for_title = max_base_len - len(trimmed_base) - fixed_no_title - 1
        if remaining_for_title > 0 and safe_ch_title:
            trimmed_title = safe_ch_title[:remaining_for_title].rstrip("._- ")
            if trimmed_title:
                return f"{trimmed_base}_{ch_num}_{trimmed_title}_{ch_job_hash}"
        return f"{trimmed_base}_{ch_num}_{ch_job_hash}"

    full_stem = f"{base_name_without_hash}_{ch_job_hash}"
    if len(full_stem) <= max_base_len:
        return full_stem
    base_max = max(1, max_base_len - len(ch_job_hash) - 1)
    trimmed_base = (base_name_without_hash[:base_max].rstrip("._- ")
                    or base_name_without_hash[:base_max])
    return f"{trimmed_base}_{ch_job_hash}"


def resolve_stage_upscale_algo(options, key):
    """Return the concrete upscale algorithm for a multi-stage hop.

    `key` is either "stage1_upscale_algo" (intermediate hop) or
    "stage2_upscale_algo" (final hop). A missing or "source" value means
    "inherit the main Upscale Algo control", which is what keeps every
    pre-v8.59 preset and queued job byte-identical.
    """
    raw = str(options.get(key, DEFAULT_STAGE_UPSCALE_ALGO) or "").strip()
    if not raw or raw == STAGE_UPSCALE_INHERIT:
        raw = str(options.get("upscale_algo", DEFAULT_UPSCALE_ALGO) or "").strip()
    if raw not in STAGE_UPSCALE_ALGOS:
        return DEFAULT_UPSCALE_ALGO
    return raw


def resolve_stage_upscale_level(options, key, algo):
    """Return the (algorithm-specific) level for a multi-stage hop.

    For nvvfx-superres this is the SuperRes mode ("0"/"1"); for ngx-vsr
    it is the VSR quality ("1".."4"). "source" inherits the matching
    main control. Returns None for classical algorithms, which have no
    level in this pipeline.

    v8.59: the NGX VSR dropdown shows a descriptive label rather than
    the bare number, so a value may arrive as "3 (High - recommended
    balance)". stage_level_from_display() normalizes it back to "3"
    before it reaches `--vpp-resize ngx,vsr-quality=`.
    """
    valid = STAGE_UPSCALE_LEVELS.get(algo)
    if not valid:
        return None
    main_key = ("nvenc_superres_mode" if algo == "nvvfx-superres"
                else "nvenc_ngx_vsr_quality")
    main_default = (DEFAULT_NVENC_SUPERRES_MODE if algo == "nvvfx-superres"
                    else DEFAULT_NVENC_NGX_VSR_QUALITY)
    raw = str(options.get(key, DEFAULT_STAGE_UPSCALE_LEVEL) or "").strip()
    if not raw or raw == STAGE_UPSCALE_INHERIT:
        raw = str(options.get(main_key, main_default) or "").strip()
    # Normalize after the inherit hop: either the stage value or the
    # inherited main value may be a descriptive dropdown label.
    raw = stage_level_from_display(raw, algo)
    if raw not in valid:
        return main_default
    return raw


def stage_level_display_options(algo, include_inherit=False):
    """Dropdown entries for a per-stage level picker.

    For ngx-vsr each entry carries its meaning (see
    NGX_VSR_LEVEL_LABELS) so the user does not have to guess what
    quality 3 means; for nvvfx-superres the entries carry the mode's
    priority (see NVVFX_SUPERRES_MODE_LABELS). The stored option value
    stays the bare number either way.
    """
    valid = list(STAGE_UPSCALE_LEVELS.get(algo, []))
    if algo == "ngx-vsr":
        opts = [NGX_VSR_LEVEL_LABELS.get(v, v) for v in valid]
    elif algo == "nvvfx-superres":
        opts = [NVVFX_SUPERRES_MODE_LABELS.get(v, v) for v in valid]
    else:
        opts = valid
    if include_inherit:
        opts = [STAGE_UPSCALE_INHERIT_LABEL] + opts
    return opts


def stage_level_display(level, algo=None):
    """Display text for one stored level value."""
    raw = str(level or "").strip()
    if algo == "ngx-vsr":
        return NGX_VSR_LEVEL_LABELS.get(raw, raw)
    if algo == "nvvfx-superres":
        return NVVFX_SUPERRES_MODE_LABELS.get(raw, raw)
    # No algorithm given (or a classical one): map whichever table knows
    # the value, preferring the NGX quality labels.
    return NGX_VSR_LEVEL_LABELS.get(
        raw, NVVFX_SUPERRES_MODE_LABELS.get(raw, raw))


def normalize_strength_value(raw):
    """Normalize an NVVFX SuperRes strength value to a float string.

    Accepts any float in 0.0 - 1.0 and returns it in a stable form
    ("0.8", "1.0", "0"). Returns None for "not specified", for anything
    that is not a number, and for out-of-range input, so a malformed
    value can never reach `--vpp-resize`.
    """
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    low, high = NVVFX_SUPERRES_STRENGTH_RANGE
    if value < low or value > high:
        return None
    return f"{value:g}"


def resolve_stage_upscale_strength(options, key, algo):
    """Return the NVVFX SuperRes strength for a multi-stage hop.

    Returns None for every non-nvvfx-superres algorithm, and also when
    the value resolves to "not specified" -- in both cases the
    superres-strength token is omitted from --vpp-resize entirely.

    "source" (or a missing key) inherits the main strength control, so a
    per-stage control can stay blank and still follow the main one. The
    STAGE_STRENGTH_OFF sentinel means "explicitly send no strength for
    this hop", which is how a stage opts out while the main control has
    one set.
    """
    if algo != "nvvfx-superres":
        return None
    raw = options.get(key, DEFAULT_STAGE_UPSCALE_STRENGTH)
    text = "" if raw is None else str(raw).strip()
    if text == STAGE_STRENGTH_OFF or text.lower() == STAGE_STRENGTH_OFF:
        return None
    if text == STAGE_UPSCALE_INHERIT or not text:
        main = options.get("nvenc_superres_strength",
                           DEFAULT_NVENC_SUPERRES_STRENGTH)
        return normalize_strength_value(main)
    return normalize_strength_value(text)


def stage_level_from_display(display, algo):
    """Map a level dropdown entry back to its stored option value.

    The entries are descriptive strings ("3 (High - recommended
    balance)"), but the option -- and therefore the preset, the job hash
    and the NVEncC argument -- must stay the bare number.
    """
    text = str(display or "").strip()
    if text == STAGE_UPSCALE_INHERIT_LABEL:
        return STAGE_UPSCALE_INHERIT
    valid = list(STAGE_UPSCALE_LEVELS.get(algo, []))
    if text in valid:
        return text
    if algo == "ngx-vsr":
        for value in valid:
            if NGX_VSR_LEVEL_LABELS.get(value) == text:
                return value
    elif algo == "nvvfx-superres":
        for value in valid:
            if NVVFX_SUPERRES_MODE_LABELS.get(value) == text:
                return value
    return STAGE_UPSCALE_INHERIT


def option_value_from_label(value, algo, default):
    """Normalize a combobox reading back to the bare option value.

    v8.59: the Mode / Quality comboboxes show descriptive labels while
    their option must stay the bare code that presets, the job hash, and
    NVEncC consume. Passing a bare code through, and mapping a leaked
    label back, both fall out of stage_level_from_display(). Anything
    that resolves to the inherit sentinel or an unknown value falls back
    to `default` so a preset can never capture display text.
    """
    resolved = stage_level_from_display(value, algo)
    if resolved == STAGE_UPSCALE_INHERIT or resolved not in STAGE_UPSCALE_LEVELS.get(algo, []):
        return default
    return resolved


def format_stage_resize_algo(algo, level, strength=None):
    """Build the NVEncC `--vpp-resize` value for a stage algorithm.

    v8.59: for nvvfx-superres the mode is always emitted and the
    strength token is appended only when a validated 0.0-1.0 value was
    resolved. With strength unset the string is exactly what earlier
    versions produced.
    """
    if algo == "nvvfx-superres":
        mode = level if level is not None else DEFAULT_NVENC_SUPERRES_MODE
        spec = f"nvvfx-superres,superres-mode={mode}"
        norm_strength = normalize_strength_value(strength)
        if norm_strength is not None:
            spec += f",superres-strength={norm_strength}"
        return spec
    if algo == "ngx-vsr":
        return f"ngx-vsr,vsr-quality={level if level is not None else DEFAULT_NVENC_NGX_VSR_QUALITY}"
    return algo


class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip_window = None
        self.widget.bind("<Enter>", self.enter, add="+")
        self.widget.bind("<Leave>", self.leave, add="+")
        self.widget.bind("<ButtonPress>", self.leave, add="+")
        self.widget.bind("<Destroy>", self.leave, add="+")

    def enter(self, event=None):
        self._destroy_tip()
        try:
            x = self.widget.winfo_rootx() + 20
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        except tk.TclError:
            return
        try:
            self.tip_window = tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.wm_geometry(f"+{x}+{y}")
            tk.Label(tw, text=self.text, justify=tk.LEFT, background="#ffffe0",
                     relief=tk.SOLID, borderwidth=1, font=("Arial", 10),
                     wraplength=420).pack()
        except tk.TclError:
            self.tip_window = None

    def leave(self, event=None):
        self._destroy_tip()

    def _destroy_tip(self):
        if self.tip_window is not None:
            try:
                self.tip_window.destroy()
            except tk.TclError:
                pass
            self.tip_window = None


class ScrollableFrame(ttk.Frame):
    def __init__(self, container, padding=0, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        self.canvas = tk.Canvas(self, borderwidth=0, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_window = ttk.Frame(self.canvas, padding=padding)
        self.scrollable_window.bind("<Configure>",
                                    lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self._window_id = self.canvas.create_window((0, 0), window=self.scrollable_window, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel, add="+")

    def _on_canvas_configure(self, event):
        req_width = self.scrollable_window.winfo_reqwidth()
        width = max(event.width, req_width)
        self.canvas.itemconfig(self._window_id, width=width)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_mousewheel(self, event):
        if self.winfo_ismapped():
            x, y = self.winfo_pointerxy()
            try:
                widget_under_mouse = self.winfo_containing(x, y)
            except (KeyError, tk.TclError):
                return
            if widget_under_mouse and (str(widget_under_mouse).startswith(str(self)) or
                                       str(widget_under_mouse).startswith(str(self.scrollable_window))):
                if self.scrollbar.get() != (0.0, 1.0):
                    self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


class CollapsiblePane(ttk.Frame):
    def __init__(self, parent, text="", initial_state='collapsed'):
        super().__init__(parent, padding=5)
        self.columnconfigure(0, weight=1)
        self.text = text
        self._is_collapsed = tk.BooleanVar(value=(initial_state == 'collapsed'))
        self.header_frame = ttk.Frame(self, style='Header.TFrame')
        self.header_frame.grid(row=0, column=0, sticky='ew')
        self.header_frame.columnconfigure(1, weight=1)
        self.toggle_button = ttk.Label(self.header_frame,
                                       text=f"{'►' if self._is_collapsed.get() else '▼'} {self.text}",
                                       style='Header.TLabel')
        self.toggle_button.grid(row=0, column=0, sticky='w')
        self.toggle_button.bind("<Button-1>", self._toggle)
        self.container = ttk.Frame(self)
        self.container.grid(row=1, column=0, sticky='nsew', padx=5, pady=5)
        self.style = ttk.Style(self)
        self.style.configure('Header.TFrame', background='lightgray')
        self.style.configure('Header.TLabel', background='lightgray', font=('Arial', 10, 'bold'))
        if self._is_collapsed.get():
            self.container.grid_remove()

    def _toggle(self, event=None):
        self._is_collapsed.set(not self._is_collapsed.get())
        if self._is_collapsed.get():
            self.container.grid_remove()
            self.toggle_button.config(text=f"► {self.text}")
        else:
            self.container.grid()
            self.toggle_button.config(text=f"▼ {self.text}")


class WorkflowPresetManager:
    def __init__(self, filename="vid.py.preset.json"):
        self.filename = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        self.presets = {}
        self.MASTER_OPTIONS = {
            "output_mode": "local",
            "resolution": DEFAULT_RESOLUTION,
            "upscale_algo": DEFAULT_UPSCALE_ALGO,
            "output_format": DEFAULT_OUTPUT_FORMAT,
            "video_codec": DEFAULT_VIDEO_CODEC,
            "encoder_backend": DEFAULT_ENCODER_BACKEND,
            "nvenc_nvvfx_denoise": DEFAULT_NVENC_NVVFX_DENOISE,
            "nvenc_nvvfx_denoise_strength": DEFAULT_NVENC_NVVFX_DENOISE_STRENGTH,
            "nvenc_denoise_knn": DEFAULT_NVENC_DENOISE_KNN,
            "nvenc_denoise_knn_radius": DEFAULT_NVENC_DENOISE_KNN_RADIUS,
            "nvenc_denoise_knn_strength": DEFAULT_NVENC_DENOISE_KNN_STRENGTH,
            "nvenc_denoise_knn_lerp": DEFAULT_NVENC_DENOISE_KNN_LERP,
            "nvenc_denoise_knn_th_lerp": DEFAULT_NVENC_DENOISE_KNN_TH_LERP,
            "nvenc_denoise_pmd": DEFAULT_NVENC_DENOISE_PMD,
            "nvenc_denoise_pmd_apply_count": DEFAULT_NVENC_DENOISE_PMD_APPLY_COUNT,
            "nvenc_denoise_pmd_strength": DEFAULT_NVENC_DENOISE_PMD_STRENGTH,
            "nvenc_denoise_pmd_threshold": DEFAULT_NVENC_DENOISE_PMD_THRESHOLD,
            "nvenc_denoise_nlmeans": DEFAULT_NVENC_DENOISE_NLMEANS,
            "nvenc_denoise_nlmeans_sigma": DEFAULT_NVENC_DENOISE_NLMEANS_SIGMA,
            "nvenc_denoise_nlmeans_h": DEFAULT_NVENC_DENOISE_NLMEANS_H,
            "nvenc_denoise_dct": DEFAULT_NVENC_DENOISE_DCT,
            "nvenc_denoise_dct_step": DEFAULT_NVENC_DENOISE_DCT_STEP,
            "nvenc_denoise_dct_sigma": DEFAULT_NVENC_DENOISE_DCT_SIGMA,
            "nvenc_denoise_fft3d": DEFAULT_NVENC_DENOISE_FFT3D,
            "nvenc_denoise_fft3d_sigma": DEFAULT_NVENC_DENOISE_FFT3D_SIGMA,
            "nvenc_denoise_fft3d_amount": DEFAULT_NVENC_DENOISE_FFT3D_AMOUNT,
            "nvenc_denoise_conv3d": DEFAULT_NVENC_DENOISE_CONV3D,
            "nvenc_denoise_conv3d_matrix": DEFAULT_NVENC_DENOISE_CONV3D_MATRIX,
            "nvenc_denoise_conv3d_fast": DEFAULT_NVENC_DENOISE_CONV3D_FAST,
            "nvenc_superres_mode": DEFAULT_NVENC_SUPERRES_MODE,
            "nvenc_superres_strength": DEFAULT_NVENC_SUPERRES_STRENGTH,
            "multi_stage_superres": DEFAULT_MULTI_STAGE_SUPERRES,
            "stage1_upscale_algo": DEFAULT_STAGE_UPSCALE_ALGO,
            "stage1_upscale_level": DEFAULT_STAGE_UPSCALE_LEVEL,
            "stage1_upscale_strength": DEFAULT_STAGE_UPSCALE_STRENGTH,
            "stage2_upscale_algo": DEFAULT_STAGE_UPSCALE_ALGO,
            "stage2_upscale_level": DEFAULT_STAGE_UPSCALE_LEVEL,
            "stage2_upscale_strength": DEFAULT_STAGE_UPSCALE_STRENGTH,
            "nvenc_ngx_vsr_quality": DEFAULT_NVENC_NGX_VSR_QUALITY,
            "orientation": DEFAULT_ORIENTATION,
            "render_by_chapters": DEFAULT_RENDER_BY_CHAPTERS,
            "split_subtitles_by_chapter": DEFAULT_SPLIT_SUBTITLES_BY_CHAPTER,
            "split_json_by_chapter": DEFAULT_SPLIT_JSON_BY_CHAPTER,
            "chapter_json_suffix": DEFAULT_CHAPTER_JSON_SUFFIX,
            "max_size_mb": DEFAULT_MAX_SIZE_MB,
            "max_duration": DEFAULT_MAX_DURATION,
            "add_blank_end": DEFAULT_ADD_BLANK_END,
            "blank_end_duration": DEFAULT_BLANK_END_DURATION,
            "manual_bitrate": "0",
            "override_bitrate": False,
            "aspect_mode": DEFAULT_ASPECT_MODE,
            "aspect_blur": False,
            "aspect_pixelate": False,
            "aspect_ambient": False,
            "pad_color": DEFAULT_PAD_COLOR,
            "video_offset_x": DEFAULT_VIDEO_OFFSET_X,
            "video_offset_y": DEFAULT_VIDEO_OFFSET_Y,
            "video_offset_units": DEFAULT_VIDEO_OFFSET_UNITS,
            "pixelate_multiplier": DEFAULT_PIXELATE_MULTIPLIER,
            "ambient_spread": DEFAULT_AMBIENT_SPREAD,
            "pixelate_brightness": DEFAULT_PIXELATE_BRIGHTNESS,
            "pixelate_saturation": DEFAULT_PIXELATE_SATURATION,
            "blur_sigma": DEFAULT_BLUR_SIGMA,
            "blur_steps": DEFAULT_BLUR_STEPS,
            "ambient_engine": DEFAULT_AMBIENT_ENGINE,
            "horizontal_aspect": DEFAULT_HORIZONTAL_ASPECT,
            "vertical_aspect": DEFAULT_VERTICAL_ASPECT,
            "merged_aspect": DEFAULT_HORIZONTAL_ASPECT,
            "hybrid_top_aspect": "16:9",
            "hybrid_block_offset_units": DEFAULT_HYBRID_BLOCK_OFFSET_UNITS,
            "hybrid_top_mode": DEFAULT_HYBRID_TOP_MODE,
            "hybrid_top_path": "",
            "hybrid_top_offset_x": DEFAULT_HYBRID_TOP_OFFSET_X,
            "hybrid_top_offset_y": DEFAULT_HYBRID_TOP_OFFSET_Y,
            "hybrid_top_zoom": DEFAULT_HYBRID_TOP_ZOOM,
            "hybrid_top_pad_color": DEFAULT_HYBRID_TOP_PAD_COLOR,
            "hybrid_bottom_aspect": "4:5",
            "hybrid_bottom_mode": DEFAULT_HYBRID_BOTTOM_MODE,
            "hybrid_bottom_path": "",
            "hybrid_bottom_offset_x": DEFAULT_HYBRID_BOTTOM_OFFSET_X,
            "hybrid_bottom_offset_y": DEFAULT_HYBRID_BOTTOM_OFFSET_Y,
            "hybrid_bottom_zoom": DEFAULT_HYBRID_BOTTOM_ZOOM,
            "hybrid_bottom_pad_color": DEFAULT_HYBRID_BOTTOM_PAD_COLOR,
            "hybrid_composite_pad": DEFAULT_HYBRID_COMPOSITE_PAD,
            "hybrid_composite_pad_color": DEFAULT_HYBRID_COMPOSITE_PAD_COLOR,
            "hybrid_composite_pad_anchor": DEFAULT_HYBRID_COMPOSITE_PAD_ANCHOR,
            "hybrid_composite_offset_x": DEFAULT_HYBRID_COMPOSITE_OFFSET_X,
            "hybrid_composite_offset_y": DEFAULT_HYBRID_COMPOSITE_OFFSET_Y,
            "hybrid_composite_offset_units": DEFAULT_HYBRID_COMPOSITE_OFFSET_UNITS,
            "hybrid_layout": DEFAULT_HYBRID_LAYOUT,
            "hybrid_swap_sources": DEFAULT_HYBRID_SWAP_SOURCES,
            "hybrid_top_suffix": "-top",
            "hybrid_bot_suffix": "-bot",
            "fruc": DEFAULT_FRUC,
            "fruc_fps": DEFAULT_FRUC_FPS,
            "generate_log": False,
            "close_gui_on_processing": True,
            "hibernate_when_done": False,
            "burn_subtitles": DEFAULT_BURN_SUBTITLES,
            "use_sharpening": DEFAULT_USE_SHARPENING,
            "ffmpeg_denoise_vulkan": DEFAULT_FFMPEG_DENOISE_VULKAN,
            "sharpening_algo": DEFAULT_SHARPENING_ALGO,
            "sharpening_strength": DEFAULT_SHARPENING_STRENGTH,
            "subfolder_mode": DEFAULT_SUBFOLDER_MODE,
            "output_to_subfolders": DEFAULT_OUTPUT_TO_SUBFOLDERS,
            "output_subfolder_by_subtitle": DEFAULT_SUBFOLDER_BY_SUBTITLE,
            "group_by_preset": DEFAULT_GROUP_BY_PRESET,
            "group_by_video": DEFAULT_GROUP_BY_VIDEO,
            "group_by_resolution": DEFAULT_GROUP_BY_RESOLUTION,
            "group_by_dr": DEFAULT_GROUP_BY_DR,
            "group_by_language": DEFAULT_GROUP_BY_LANGUAGE,
            "subfolder_override": DEFAULT_SUBFOLDER_OVERRIDE,
            "normalize_audio": DEFAULT_NORMALIZE_AUDIO,
            "use_dynaudnorm": DEFAULT_USE_DYNAUDNORM,
            "dyn_frame_len": DEFAULT_DYNAUDNORM_FRAME_LEN,
            "dyn_gauss_win": DEFAULT_DYNAUDNORM_GAUSS_WIN,
            "dyn_peak": DEFAULT_DYNAUDNORM_PEAK,
            "dyn_max_gain": DEFAULT_DYNAUDNORM_MAX_GAIN,
            "use_loudness_war": DEFAULT_USE_LOUDNESS_WAR,
            "comp_threshold": DEFAULT_COMPRESSOR_THRESHOLD,
            "comp_ratio": DEFAULT_COMPRESSOR_RATIO,
            "comp_attack": DEFAULT_COMPRESSOR_ATTACK,
            "comp_release": DEFAULT_COMPRESSOR_RELEASE,
            "comp_makeup": DEFAULT_COMPRESSOR_MAKEUP,
            "limit_limit": DEFAULT_LIMITER_LIMIT,
            "measure_loudness": DEFAULT_MEASURE_LOUDNESS,
            # === v8.25: per-track loudness scope ===
            "loudness_apply_mono": DEFAULT_LOUDNESS_APPLY_MONO,
            "loudness_apply_stereo": DEFAULT_LOUDNESS_APPLY_STEREO,
            "loudness_apply_surround_51": DEFAULT_LOUDNESS_APPLY_SURROUND_51,
            "loudness_apply_eclipsa": DEFAULT_LOUDNESS_APPLY_ECLIPSA,
            "loudness_target": DEFAULT_LOUDNESS_TARGET,
            "loudness_range": DEFAULT_LOUDNESS_RANGE,
            "true_peak": DEFAULT_TRUE_PEAK,
            "audio_mono": DEFAULT_AUDIO_MONO,
            "audio_stereo_downmix": DEFAULT_AUDIO_STEREO_DOWNMIX,
            "audio_stereo_sofalizer": DEFAULT_AUDIO_STEREO_SOFALIZER,
            "audio_surround_51": DEFAULT_AUDIO_SURROUND_51,
            "audio_passthrough": DEFAULT_AUDIO_PASSTHROUGH,
            "audio_delivery_target": DEFAULT_DELIVERY_TARGET,
            "sofa_file": DEFAULT_SOFA_PATH,
            "sofa_gain": DEFAULT_SOFA_GAIN,
            "sofa_normalize": DEFAULT_SOFA_NORMALIZE,
            "sofa_limiter": DEFAULT_SOFA_LIMITER,
            "sofa_limiter_limit": DEFAULT_SOFA_LIMITER_LIMIT,
            "sofa_speakers": DEFAULT_SOFA_SPEAKERS,
            "lut_file": DEFAULT_LUT_PATH,
            "subtitle_font": DEFAULT_SUBTITLE_FONT,
            "language_font_overrides": DEFAULT_LANGUAGE_FONT_OVERRIDES,
            "subtitle_font_size": DEFAULT_SUBTITLE_FONT_SIZE,
            "subtitle_alignment": DEFAULT_SUBTITLE_ALIGNMENT,
            "subtitle_pipeline": DEFAULT_SUBTITLE_PIPELINE,
            "subtitle_check_font_compatibility": DEFAULT_SUBTITLE_CHECK_FONT_COMPATIBILITY,
            "subtitle_bold": DEFAULT_SUBTITLE_BOLD,
            "subtitle_italic": DEFAULT_SUBTITLE_ITALIC,
            "subtitle_underline": DEFAULT_SUBTITLE_UNDERLINE,
            "subtitle_margin_v": DEFAULT_SUBTITLE_MARGIN_V,
            "subtitle_margin_l": DEFAULT_SUBTITLE_MARGIN_L,
            "subtitle_margin_r": DEFAULT_SUBTITLE_MARGIN_R,
            "subtitle_seam_h_offset": DEFAULT_SUBTITLE_SEAM_H_OFFSET,
            "subtitle_seam_v_offset": DEFAULT_SUBTITLE_SEAM_V_OFFSET,
            "fill_color": DEFAULT_FILL_COLOR,
            "fill_alpha": DEFAULT_FILL_ALPHA,
            "outline_color": DEFAULT_OUTLINE_COLOR,
            "outline_alpha": DEFAULT_OUTLINE_ALPHA,
            "outline_width": DEFAULT_OUTLINE_WIDTH,
            "shadow_color": DEFAULT_SHADOW_COLOR,
            "shadow_alpha": DEFAULT_SHADOW_ALPHA,
            "shadow_offset_x": DEFAULT_SHADOW_OFFSET_X,
            "shadow_offset_y": DEFAULT_SHADOW_OFFSET_Y,
            "shadow_blur": DEFAULT_SHADOW_BLUR,
            "shadow_blur_only": DEFAULT_SHADOW_BLUR_ONLY,
            "shadow_spread": DEFAULT_SHADOW_SPREAD,
            "shadow_blur_mode": DEFAULT_SHADOW_BLUR_MODE,
            "subtitle_border_style": DEFAULT_SUBTITLE_BORDER_STYLE,
            "subtitle_spacing": DEFAULT_SUBTITLE_SPACING,
            "subtitle_line_spacing": DEFAULT_SUBTITLE_LINE_SPACING,
            "subtitle_bg_enabled": DEFAULT_SUBTITLE_BG_ENABLED,
            "subtitle_bg_mode": DEFAULT_SUBTITLE_BG_MODE,
            "subtitle_bg_color": DEFAULT_SUBTITLE_BG_COLOR,
            "subtitle_bg_alpha": DEFAULT_SUBTITLE_BG_ALPHA,
            "subtitle_bg_radius": DEFAULT_SUBTITLE_BG_RADIUS,
            "subtitle_bg_pad_x": DEFAULT_SUBTITLE_BG_PAD_X,
            "subtitle_bg_pad_y": DEFAULT_SUBTITLE_BG_PAD_Y,
            "reformat_subtitles": DEFAULT_REFORMAT_SUBTITLES,
            "wrap_limit": DEFAULT_WRAP_LIMIT,
            "subtitle_max_lines": DEFAULT_SUBTITLE_MAX_LINES,
            "preserve_multiline_subs": DEFAULT_MULTILINE_WRAP,
            "nvenc_preset": DEFAULT_NVENC_PRESET,
            "nvenc_tune": DEFAULT_NVENC_TUNE,
            "nvenc_profile_sdr": DEFAULT_NVENC_PROFILE_SDR,
            "nvenc_profile_hdr": DEFAULT_NVENC_PROFILE_HDR,
            "nvenc_rc_lookahead": DEFAULT_NVENC_RC_LOOKAHEAD,
            "nvenc_multipass": DEFAULT_NVENC_MULTIPASS,
            "nvenc_spatial_aq": DEFAULT_NVENC_SPATIAL_AQ,
            "nvenc_temporal_aq": DEFAULT_NVENC_TEMPORAL_AQ,
            "nvenc_bframes": DEFAULT_NVENC_BFRAMES,
            "nvenc_b_ref_mode": DEFAULT_NVENC_B_REF_MODE,
            "nvencc_decode_mode": DEFAULT_NVENCC_DECODE_MODE,
            "nvencc_color_tag_mode": DEFAULT_NVENCC_COLOR_TAG_MODE,
            "nvencc_color_prim": DEFAULT_NVENCC_COLOR_PRIM,
            "nvencc_color_transfer": DEFAULT_NVENCC_COLOR_TRANSFER,
            "nvencc_color_matrix": DEFAULT_NVENCC_COLOR_MATRIX,
            "nvencc_output_depth": DEFAULT_NVENCC_OUTPUT_DEPTH,
            "nvencc_strict_no_color_tagging": DEFAULT_NVENCC_STRICT_NO_COLOR_TAGGING,
            "nvencc_subburn_shaping": DEFAULT_NVENCC_SUBBURN_SHAPING,
            "nvencc_subburn_brightness": DEFAULT_NVENCC_SUBBURN_BRIGHTNESS,
            "nvencc_subburn_contrast": DEFAULT_NVENCC_SUBBURN_CONTRAST,
            "nvencc_subburn_transparency": DEFAULT_NVENCC_SUBBURN_TRANSPARENCY,
            "nvencc_subburn_ts_offset": DEFAULT_NVENCC_SUBBURN_TS_OFFSET,
            "ffmpeg_threads": DEFAULT_FFMPEG_THREADS,
            "ffmpeg_priority": DEFAULT_FFMPEG_PRIORITY,
            "encoder_family": DEFAULT_ENCODER_FAMILY,
            "cpu_x264_preset": DEFAULT_CPU_X264_PRESET,
            "cpu_x265_preset": DEFAULT_CPU_X265_PRESET,
            "cpu_svtav1_preset": DEFAULT_CPU_SVTAV1_PRESET,
            "cpu_crf": DEFAULT_CPU_CRF,
            "output_suffix_override": "",
            "title_burn_enabled": DEFAULT_TITLE_BURN_ENABLED,
            "title_json_suffix": DEFAULT_TITLE_JSON_SUFFIX,
            "title_remove_hashtags": DEFAULT_TITLE_REMOVE_HASHTAGS,
            "title_enable_emoji": DEFAULT_TITLE_ENABLE_EMOJI,
            "title_autodetect": DEFAULT_TITLE_AUTODETECT,
            "title_override_text": DEFAULT_TITLE_OVERRIDE_TEXT,
            "title_fallback_text": DEFAULT_TITLE_FALLBACK_TEXT,
            "title_start_time": DEFAULT_TITLE_START_TIME,
            "title_end_time": DEFAULT_TITLE_END_TIME,
            "title_font": DEFAULT_TITLE_FONT,
            "title_font_size": DEFAULT_TITLE_FONT_SIZE,
            "title_bold": DEFAULT_TITLE_BOLD,
            "title_italic": DEFAULT_TITLE_ITALIC,
            "title_underline": DEFAULT_TITLE_UNDERLINE,
            "title_alignment": DEFAULT_TITLE_ALIGNMENT,
            "title_seam_h_offset": DEFAULT_TITLE_SEAM_H_OFFSET,
            "title_seam_v_offset": DEFAULT_TITLE_SEAM_V_OFFSET,
            "title_reformat": DEFAULT_TITLE_REFORMAT,
            "title_max_lines": DEFAULT_TITLE_MAX_LINES,
            "title_preserve_line_breaks": DEFAULT_TITLE_PRESERVE_LINE_BREAKS,
            "title_check_font_compatibility": DEFAULT_TITLE_CHECK_FONT_COMPATIBILITY,
            "title_pipeline": DEFAULT_TITLE_PIPELINE,
            "title_language_font_overrides": DEFAULT_TITLE_LANGUAGE_FONT_OVERRIDES,
            "title_margin_v": DEFAULT_TITLE_MARGIN_V,
            "title_margin_l": DEFAULT_TITLE_MARGIN_L,
            "title_margin_r": DEFAULT_TITLE_MARGIN_R,
            "title_fill_color": DEFAULT_TITLE_FILL_COLOR,
            "title_fill_alpha": DEFAULT_TITLE_FILL_ALPHA,
            "title_outline_color": DEFAULT_TITLE_OUTLINE_COLOR,
            "title_outline_alpha": DEFAULT_TITLE_OUTLINE_ALPHA,
            "title_outline_width": DEFAULT_TITLE_OUTLINE_WIDTH,
            "title_shadow_color": DEFAULT_TITLE_SHADOW_COLOR,
            "title_shadow_alpha": DEFAULT_TITLE_SHADOW_ALPHA,
            "title_shadow_offset_x": DEFAULT_TITLE_SHADOW_OFFSET_X,
            "title_shadow_offset_y": DEFAULT_TITLE_SHADOW_OFFSET_Y,
            "title_shadow_blur": DEFAULT_TITLE_SHADOW_BLUR,
            "title_shadow_blur_only": DEFAULT_TITLE_SHADOW_BLUR_ONLY,
            "title_shadow_spread": DEFAULT_TITLE_SHADOW_SPREAD,
            "title_shadow_blur_mode": DEFAULT_TITLE_SHADOW_BLUR_MODE,
            "title_border_style": DEFAULT_TITLE_BORDER_STYLE,
            "title_spacing": DEFAULT_TITLE_SPACING,
            "title_line_spacing": DEFAULT_TITLE_LINE_SPACING,
            "title_wrap_limit": DEFAULT_TITLE_WRAP_LIMIT,
            "title_bg_enabled": DEFAULT_TITLE_BG_ENABLED,
            "title_bg_mode": DEFAULT_TITLE_BG_MODE,
            "title_bg_color": DEFAULT_TITLE_BG_COLOR,
            "title_bg_alpha": DEFAULT_TITLE_BG_ALPHA,
            "title_bg_radius": DEFAULT_TITLE_BG_RADIUS,
            "title_bg_pad_x": DEFAULT_TITLE_BG_PAD_X,
            "title_bg_pad_y": DEFAULT_TITLE_BG_PAD_Y,
            "chroma_subsampling": DEFAULT_CHROMA_SUBSAMPLING,
            "color_preset_sdr": DEFAULT_COLOR_PRESET_SDR,
            "color_preset_hdr": DEFAULT_COLOR_PRESET_HDR,
            "hdr_master_display": DEFAULT_HDR_MASTER_DISPLAY,
            "hdr_max_cll": DEFAULT_HDR_MAX_CLL,
            "dovi_mastering_id": DEFAULT_DOVI_MASTERING_ID,
            "dovi_analysis_tuning": DEFAULT_DOVI_ANALYSIS_TUNING,
            "dovi_keep_xml": DEFAULT_DOVI_KEEP_XML,
            "sdr_to_hdr": DEFAULT_SDR_TO_HDR,
            "sdr_to_hdr_working_res": DEFAULT_SDR_TO_HDR_WORKING_RES,
            "truehdr_pipeline": DEFAULT_TRUEHDR_PIPELINE,
            "truehdr_contrast": DEFAULT_TRUEHDR_CONTRAST,
            "truehdr_saturation": DEFAULT_TRUEHDR_SATURATION,
            "truehdr_middlegray": DEFAULT_TRUEHDR_MIDDLEGRAY,
            "nvenc_intermediate_all_i": DEFAULT_NVENC_INTERMEDIATE_ALL_I,
            "hdr_to_sdr_lut": DEFAULT_HDR_TO_SDR_LUT,
            "hdr_embed_lut": DEFAULT_HDR_EMBED_LUT,
            "hdr_lut_file": DEFAULT_HDR_LUT_PATH,
        }
        self.load_presets()

    def load_presets(self):
        if os.path.exists(self.filename):
            try:
                with open(self.filename, 'r') as f:
                    self.presets = json.load(f)
                return
            except Exception as e:
                print(f"[WARN] Failed to load presets from {self.filename}: {e}. Loading defaults.")
        self.presets = self.get_default_presets()
        self.save_presets()

    def save_presets(self):
        try:
            with open(self.filename, 'w') as f:
                json.dump(self.presets, f, indent=4)
        except Exception as e:
            print(f"[ERROR] Failed to save presets to {self.filename}: {e}")

    def get_preset_names(self):
        return sorted(list(self.presets.keys()))

    def get_preset(self, name):
        preset = self.presets.get(name)
        if not preset:
            return None
        full_options = copy.deepcopy(self.MASTER_OPTIONS)
        preset_opts = preset.get('options', {})
        for k, v in preset_opts.items():
            if v is not None:
                if k in ("hybrid_top_path", "hybrid_bottom_path"):
                    continue
                # v8.65: titles are per-job; never load one from a preset.
                if k in PER_JOB_TITLE_KEYS:
                    continue
                if k == "sofa_file" and not str(v).strip():
                    continue
                if k == "sofa_speakers" and not str(v).strip():
                    continue
                if k == "chroma_subsampling":
                    v = _normalize_chroma_code(v)
                full_options[k] = v
        return {"options": full_options, "triggers": preset.get('triggers', {})}

    def save_preset(self, name, options, triggers):
        clean_options = copy.deepcopy(options)
        clean_options["hybrid_top_path"] = ""
        clean_options["hybrid_bottom_path"] = ""
        clean_options.pop("_duo_color_mismatch", None)
        # v8.65: titles are per-job (detected from JSON or typed for one
        # video); persisting them would stamp one video's title onto every
        # job created from the preset. Use title_fallback_text instead.
        clean_options["title_override_text"] = ""
        clean_options.pop("_title_source", None)
        if "chroma_subsampling" in clean_options:
            clean_options["chroma_subsampling"] = _normalize_chroma_code(clean_options["chroma_subsampling"])
        self.presets[name] = {"options": clean_options, "triggers": triggers}
        self.save_presets()

    def delete_preset(self, name):
        if name in self.presets:
            del self.presets[name]
            self.save_presets()

    def rename_preset(self, old_name, new_name):
        if old_name not in self.presets:
            return False
        if new_name in self.presets:
            return False
        self.presets[new_name] = self.presets.pop(old_name)
        self.save_presets()
        return True

    def get_default_presets(self):
        h_clean_opts = {
            "orientation": "horizontal + vertical",
            "merged_aspect": "16:9",
            "resolution": "2160p",
            "normalize_audio": False,
            "audio_delivery_target": "archival",
            "audio_passthrough": True,
            "audio_stereo_downmix": False,
            "burn_subtitles": False,
        }
        h_clean = {"options": h_clean_opts,
                   "triggers": {"video_trigger": "Always (Clean/Backup)",
                                "on_scan_subs": False, "auto_detect_subs": False,
                                "suffix_filter": None, "exclude_suffix_filter": None,
                                "require_chapters": False}}
        v_hybrid_opts = {
            "orientation": "hybrid (stacked)",
            "resolution": "2160p", "normalize_audio": False,
            "audio_delivery_target": "archival",
            "audio_passthrough": True,
            "audio_stereo_downmix": False,
            "burn_subtitles": True, "subtitle_alignment": "seam",
        }
        v_hybrid = {"options": v_hybrid_opts,
                    "triggers": {"video_trigger": "Never", "on_scan_subs": True,
                                 "auto_detect_subs": False, "suffix_filter": None,
                                 "exclude_suffix_filter": None,
                                 "require_chapters": False}}
        h_hardsub_opts = copy.deepcopy(h_clean_opts)
        h_hardsub_opts["burn_subtitles"] = True
        h_hardsub_opts["subtitle_alignment"] = "bottom"
        h_hardsub_opts["orientation"] = "horizontal + vertical"
        h_hardsub = {"options": h_hardsub_opts,
                     "triggers": {"video_trigger": "Never", "on_scan_subs": True,
                                  "auto_detect_subs": False, "suffix_filter": "-zh",
                                  "exclude_suffix_filter": None,
                                  "require_chapters": False}}
        return {"Horizontal Clean": h_clean,
                "Vertical Hybrid Seam Hardsub": v_hybrid,
                "Horizontal Hardsub (-zh)": h_hardsub}

DENOISE_PRESETS = {
    "Custom": {},
    "Gold Standard (NLMeans + FFT3D)": {
        "nvenc_nvvfx_denoise": False,
        "nvenc_denoise_knn": False,
        "nvenc_denoise_pmd": False,
        "nvenc_denoise_nlmeans": True,
        "nvenc_denoise_nlmeans_sigma": "0.005",
        "nvenc_denoise_nlmeans_h": "0.05",
        "nvenc_denoise_dct": False,
        "nvenc_denoise_fft3d": True,
        "nvenc_denoise_fft3d_sigma": "1.50",
        "nvenc_denoise_fft3d_amount": "1.00",
        "nvenc_denoise_conv3d": False
    },
    "Modern AI (NVVFX + Conv3D)": {
        "nvenc_nvvfx_denoise": True,
        "nvenc_nvvfx_denoise_strength": "1",
        "nvenc_denoise_knn": False,
        "nvenc_denoise_pmd": False,
        "nvenc_denoise_nlmeans": False,
        "nvenc_denoise_dct": False,
        "nvenc_denoise_fft3d": False,
        "nvenc_denoise_conv3d": True,
        "nvenc_denoise_conv3d_matrix": "standard",
        "nvenc_denoise_conv3d_fast": False
    },
    "Anime / Animation (PMD + DCT)": {
        "nvenc_nvvfx_denoise": False,
        "nvenc_denoise_knn": False,
        "nvenc_denoise_pmd": True,
        "nvenc_denoise_pmd_apply_count": "2",
        "nvenc_denoise_pmd_strength": "100.00",
        "nvenc_denoise_pmd_threshold": "100.00",
        "nvenc_denoise_nlmeans": False,
        "nvenc_denoise_dct": True,
        "nvenc_denoise_dct_step": "2",
        "nvenc_denoise_dct_sigma": "4.0",
        "nvenc_denoise_fft3d": False,
        "nvenc_denoise_conv3d": False
    }
}

class VideoProcessorApp:
    def __init__(self, root, initial_files, output_mode):
        self.root = root
        self.root.title("Video Processing Tool (vid.py)")
        try:
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
            init_w = min(1400, max(1100, screen_w - 60))
            init_h = min(850, max(650, screen_h - 90))
            self.root.geometry(f"{init_w}x{init_h}")
        except Exception:
            self.root.geometry("1400x850")
        self.root.minsize(1050, 600)
        self.output_mode = output_mode
        self.processing_jobs = []
        self._job_sort_key = None
        self._job_sort_desc = False
        self.input_files = []
        self.filtered_input_indices = []
        self.preset_manager = WorkflowPresetManager()
        self._is_loading_job_to_gui = False
        self._cached_audio_state = None
        self._cached_aspect_state = None

        self.current_preset_var = tk.StringVar(
            value=self.preset_manager.get_preset_names()[0] if self.preset_manager.get_preset_names() else "")
        self.preset_search_var = tk.StringVar(value="")
        self.preset_search_var.trace_add("write", lambda *args: self._on_preset_search_changed())
        self._preset_search_popup = None
        self._preset_search_listbox = None
        self._preset_search_has_matches = False
        self.trigger_video_always_var = tk.BooleanVar(value=False)
        self.trigger_video_fallback_var = tk.BooleanVar(value=False)
        self.trigger_scan_subs_var = tk.BooleanVar(value=False)
        self.trigger_autodetect_subs_var = tk.BooleanVar(value=False)
        self.trigger_suffix_enable_var = tk.BooleanVar(value=False)
        self.trigger_include_suffix_var = tk.BooleanVar(value=False)
        self.trigger_suffix_var = tk.StringVar(value="")
        self.trigger_exclude_suffix_enable_var = tk.BooleanVar(value=False)
        self.trigger_exclude_suffix_var = tk.StringVar(value="")
        self.trigger_video_exclude_enable_var = tk.BooleanVar(value=False)
        self.trigger_video_exclude_var = tk.StringVar(value="")
        self.trigger_duo_top_suffix_var = tk.StringVar(value="")
        self.trigger_duo_bot_suffix_var = tk.StringVar(value="")
        self.trigger_source_hdr_filter_var = tk.StringVar(value=TRIGGER_SOURCE_HDR_FILTER_ANY)
        self.trigger_source_orient_filter_var = tk.StringVar(value=TRIGGER_ORIENT_ANY)
        self.trigger_duo_bot_orient_filter_var = tk.StringVar(value=TRIGGER_ORIENT_ANY)
        self.trigger_require_chapters_var = tk.BooleanVar(value=DEFAULT_TRIGGER_REQUIRE_CHAPTERS)
        self.output_suffix_override_var = tk.StringVar(value="")
        self.output_suffix_override_var.trace_add("write",
                                                  lambda *args: self._update_selected_jobs("output_suffix_override"))
        self.input_filter_var = tk.StringVar(value="")
        self.input_filter_inverse_var = tk.BooleanVar(value=False)
        self.input_filter_var.trace_add("write", lambda *args: self.refresh_input_listbox())
        self.input_filter_inverse_var.trace_add("write", lambda *args: self.refresh_input_listbox())

        self.output_mode_var = tk.StringVar(value=output_mode)
        self.resolution_var = tk.StringVar(value=DEFAULT_RESOLUTION)
        self.upscale_algo_var = tk.StringVar(value=DEFAULT_UPSCALE_ALGO)
        self.upscale_algo_var.trace_add('write', lambda *args: [self._toggle_superres_options(),
                                                                self._apply_backend_constraints()])
        self.output_format_var = tk.StringVar(value=DEFAULT_OUTPUT_FORMAT)
        self.video_codec_var = tk.StringVar(value=DEFAULT_VIDEO_CODEC)
        self.video_codec_var.trace_add('write', lambda *args: [self._update_selected_jobs('video_codec'),
                                                               self._update_chroma_options()])

        self.chroma_subsampling_var = tk.StringVar(value=DEFAULT_CHROMA_SUBSAMPLING)
        self.chroma_subsampling_var.trace_add('write', self._on_chroma_var_changed)
        self.color_preset_sdr_var = tk.StringVar(value=DEFAULT_COLOR_PRESET_SDR)
        self.color_preset_sdr_var.trace_add('write', lambda *args: self._update_selected_jobs('color_preset_sdr'))
        self.color_preset_hdr_var = tk.StringVar(value=DEFAULT_COLOR_PRESET_HDR)
        self.color_preset_hdr_var.trace_add('write', lambda *args: self._update_selected_jobs('color_preset_hdr'))
        self.hdr_master_display_var = tk.StringVar(value=DEFAULT_HDR_MASTER_DISPLAY)
        self.hdr_master_display_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('hdr_master_display'))
        self.hdr_max_cll_var = tk.StringVar(value=DEFAULT_HDR_MAX_CLL)
        self.hdr_max_cll_var.trace_add('write', lambda *args: self._update_selected_jobs('hdr_max_cll'))

        self.encoder_backend_var = tk.StringVar(value=DEFAULT_ENCODER_BACKEND)
        self.encoder_backend_var.trace_add('write', lambda *args: [
            self._update_selected_jobs('encoder_backend'),
            self._update_upscale_algo_options(),
            self._toggle_superres_options(),
            self._apply_backend_constraints(),
            self._update_chroma_options()])
        self.nvenc_superres_mode_var = tk.StringVar(value=DEFAULT_NVENC_SUPERRES_MODE)
        self.nvenc_superres_mode_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('nvenc_superres_mode'))
        # v8.59: NVVFX SuperRes strength (0.0 - 1.0 float). The option is
        # empty until the user ticks "Specify", so no superres-strength
        # token is emitted and every pre-existing command line is
        # unchanged. The entry text is validated on commit.
        self.nvenc_superres_strength_specify_var = tk.BooleanVar(value=False)
        self.nvenc_superres_strength_var = tk.StringVar(value=DEFAULT_NVENC_SUPERRES_STRENGTH)
        self.nvenc_superres_strength_specify_var.trace_add(
            'write', lambda *args: [self._sync_superres_strength_controls(),
                                    self._update_selected_jobs('nvenc_superres_strength')])
        self.nvenc_nvvfx_denoise_var = tk.BooleanVar(value=DEFAULT_NVENC_NVVFX_DENOISE)
        self.nvenc_nvvfx_denoise_strength_var = tk.StringVar(value=DEFAULT_NVENC_NVVFX_DENOISE_STRENGTH)
        self.nvenc_nvvfx_denoise_strength_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_nvvfx_denoise_strength'))
        self.nvenc_nvvfx_denoise_strength_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_nvvfx_denoise_var.trace_add('write', lambda *args: self._sync_denoise_controls())
        self.nvenc_nvvfx_denoise_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())

        self.nvenc_denoise_knn_var = tk.BooleanVar(value=DEFAULT_NVENC_DENOISE_KNN)
        self.nvenc_denoise_knn_var.trace_add('write', lambda *args: self._sync_denoise_controls())
        self.nvenc_denoise_knn_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_knn_radius_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_KNN_RADIUS)
        self.nvenc_denoise_knn_radius_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_knn_radius'))
        self.nvenc_denoise_knn_radius_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_knn_strength_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_KNN_STRENGTH)
        self.nvenc_denoise_knn_strength_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_knn_strength'))
        self.nvenc_denoise_knn_strength_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_knn_lerp_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_KNN_LERP)
        self.nvenc_denoise_knn_lerp_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_knn_lerp'))
        self.nvenc_denoise_knn_lerp_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_knn_th_lerp_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_KNN_TH_LERP)
        self.nvenc_denoise_knn_th_lerp_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_knn_th_lerp'))
        self.nvenc_denoise_knn_th_lerp_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())

        self.nvenc_denoise_pmd_var = tk.BooleanVar(value=DEFAULT_NVENC_DENOISE_PMD)
        self.nvenc_denoise_pmd_var.trace_add('write', lambda *args: self._sync_denoise_controls())
        self.nvenc_denoise_pmd_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_pmd_apply_count_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_PMD_APPLY_COUNT)
        self.nvenc_denoise_pmd_apply_count_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_pmd_apply_count'))
        self.nvenc_denoise_pmd_apply_count_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_pmd_strength_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_PMD_STRENGTH)
        self.nvenc_denoise_pmd_strength_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_pmd_strength'))
        self.nvenc_denoise_pmd_strength_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_pmd_threshold_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_PMD_THRESHOLD)
        self.nvenc_denoise_pmd_threshold_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_pmd_threshold'))
        self.nvenc_denoise_pmd_threshold_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())

        self.nvenc_denoise_nlmeans_var = tk.BooleanVar(value=DEFAULT_NVENC_DENOISE_NLMEANS)
        self.nvenc_denoise_nlmeans_var.trace_add('write', lambda *args: self._sync_denoise_controls())
        self.nvenc_denoise_nlmeans_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_nlmeans_sigma_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_NLMEANS_SIGMA)
        self.nvenc_denoise_nlmeans_sigma_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_nlmeans_sigma'))
        self.nvenc_denoise_nlmeans_sigma_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_nlmeans_h_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_NLMEANS_H)
        self.nvenc_denoise_nlmeans_h_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_nlmeans_h'))
        self.nvenc_denoise_nlmeans_h_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())

        self.nvenc_denoise_dct_var = tk.BooleanVar(value=DEFAULT_NVENC_DENOISE_DCT)
        self.nvenc_denoise_dct_var.trace_add('write', lambda *args: self._sync_denoise_controls())
        self.nvenc_denoise_dct_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_dct_step_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_DCT_STEP)
        self.nvenc_denoise_dct_step_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_dct_step'))
        self.nvenc_denoise_dct_step_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_dct_sigma_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_DCT_SIGMA)
        self.nvenc_denoise_dct_sigma_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_dct_sigma'))
        self.nvenc_denoise_dct_sigma_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())

        self.nvenc_denoise_fft3d_var = tk.BooleanVar(value=DEFAULT_NVENC_DENOISE_FFT3D)
        self.nvenc_denoise_fft3d_var.trace_add('write', lambda *args: self._sync_denoise_controls())
        self.nvenc_denoise_fft3d_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_fft3d_sigma_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_FFT3D_SIGMA)
        self.nvenc_denoise_fft3d_sigma_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_fft3d_sigma'))
        self.nvenc_denoise_fft3d_sigma_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_fft3d_amount_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_FFT3D_AMOUNT)
        self.nvenc_denoise_fft3d_amount_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_fft3d_amount'))
        self.nvenc_denoise_fft3d_amount_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())

        self.nvenc_denoise_conv3d_var = tk.BooleanVar(value=DEFAULT_NVENC_DENOISE_CONV3D)
        self.nvenc_denoise_conv3d_var.trace_add('write', lambda *args: self._sync_denoise_controls())
        self.nvenc_denoise_conv3d_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_conv3d_matrix_var = tk.StringVar(value=DEFAULT_NVENC_DENOISE_CONV3D_MATRIX)
        self.nvenc_denoise_conv3d_matrix_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_conv3d_matrix'))
        self.nvenc_denoise_conv3d_matrix_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())
        self.nvenc_denoise_conv3d_fast_var = tk.BooleanVar(value=DEFAULT_NVENC_DENOISE_CONV3D_FAST)
        self.nvenc_denoise_conv3d_fast_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_denoise_conv3d_fast'))
        self.nvenc_denoise_conv3d_fast_var.trace_add('write', lambda *args: self._on_denoise_manual_edit())

        self.nvenc_ngx_vsr_quality_var = tk.StringVar(value=DEFAULT_NVENC_NGX_VSR_QUALITY)
        # v8.59: the NGX VSR Quality dropdown shows a descriptive label
        # ("3 (High - recommended balance)") while the variable keeps the
        # bare number. The label is refreshed explicitly -- never inside
        # this trace -- because a trace that sets the variable mid-write
        # would let get_current_gui_options() capture the label instead
        # of the number. See _sync_ngx_quality_display().
        self.nvenc_ngx_vsr_quality_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('nvenc_ngx_vsr_quality'))
        self.multi_stage_superres_var = tk.BooleanVar(value=DEFAULT_MULTI_STAGE_SUPERRES)
        self.multi_stage_superres_var.trace_add('write',
                                                lambda *args: self._update_selected_jobs('multi_stage_superres'))
        # v8.59 per-stage multi-stage overrides. "source" inherits the
        # main Upscale Algo / SuperRes Mode / VSR Quality controls.
        # Each trace refreshes the level widgets through
        # _toggle_superres_options(), which already runs the stage-algo
        # resolution, then pushes the value into the selected jobs.
        self.stage1_upscale_algo_var = tk.StringVar(value=DEFAULT_STAGE_UPSCALE_ALGO)
        self.stage1_upscale_algo_var.trace_add(
            'write', lambda *args: [self._toggle_superres_options(),
                                    self._update_selected_jobs('stage1_upscale_algo')])
        self.stage1_upscale_level_var = tk.StringVar(value=DEFAULT_STAGE_UPSCALE_LEVEL)
        self.stage1_upscale_level_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('stage1_upscale_level'))
        self.stage1_upscale_strength_var = tk.StringVar(value=DEFAULT_STAGE_UPSCALE_STRENGTH)
        self.stage1_upscale_strength_specify_var = tk.BooleanVar(value=False)
        self.stage2_upscale_algo_var = tk.StringVar(value=DEFAULT_STAGE_UPSCALE_ALGO)
        self.stage2_upscale_algo_var.trace_add(
            'write', lambda *args: [self._toggle_superres_options(),
                                    self._update_selected_jobs('stage2_upscale_algo')])
        self.stage2_upscale_level_var = tk.StringVar(value=DEFAULT_STAGE_UPSCALE_LEVEL)
        self.stage2_upscale_level_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('stage2_upscale_level'))
        self.stage2_upscale_strength_var = tk.StringVar(value=DEFAULT_STAGE_UPSCALE_STRENGTH)
        self.stage2_upscale_strength_specify_var = tk.BooleanVar(value=False)
        self.subfolder_mode_var = tk.StringVar(
            value=SUBFOLDER_MODE_DISPLAY_MAP.get(DEFAULT_SUBFOLDER_MODE, "None (Default: Output)"))
        self.output_subfolders_var = tk.BooleanVar(value=DEFAULT_OUTPUT_TO_SUBFOLDERS)
        self.output_subfolder_by_subtitle_var = tk.BooleanVar(value=DEFAULT_SUBFOLDER_BY_SUBTITLE)
        self.group_by_preset_var = tk.BooleanVar(value=DEFAULT_GROUP_BY_PRESET)
        self.group_by_video_var = tk.BooleanVar(value=DEFAULT_GROUP_BY_VIDEO)
        self.group_by_resolution_var = tk.BooleanVar(value=DEFAULT_GROUP_BY_RESOLUTION)
        self.group_by_dr_var = tk.BooleanVar(value=DEFAULT_GROUP_BY_DR)
        self.group_by_language_var = tk.BooleanVar(value=DEFAULT_GROUP_BY_LANGUAGE)
        self.subfolder_override_var = tk.StringVar(value=DEFAULT_SUBFOLDER_OVERRIDE)
        self.subfolder_override_var.trace_add('write', lambda *args: self._update_selected_jobs('subfolder_override'))
        self.render_by_chapters_var = tk.BooleanVar(value=DEFAULT_RENDER_BY_CHAPTERS)
        self.split_subtitles_by_chapter_var = tk.BooleanVar(value=DEFAULT_SPLIT_SUBTITLES_BY_CHAPTER)
        self.split_json_by_chapter_var = tk.BooleanVar(value=DEFAULT_SPLIT_JSON_BY_CHAPTER)
        self.chapter_json_suffix_var = tk.StringVar(value=DEFAULT_CHAPTER_JSON_SUFFIX)
        self.chapter_json_suffix_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('chapter_json_suffix'))
        self.chapter_metadata_json_path_var = tk.StringVar(value=DEFAULT_CHAPTER_METADATA_JSON_PATH)
        self.chapter_metadata_json_path_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('chapter_metadata_json_path'))
        self.test_all_chapters_var = tk.BooleanVar(value=False)
        self.test_chapters_spec_var = tk.StringVar(value="")
        self.orientation_var = tk.StringVar(value=DEFAULT_ORIENTATION)
        self.aspect_mode_var = tk.StringVar(value=DEFAULT_ASPECT_MODE)
        self.aspect_blur_var = tk.BooleanVar(value=False)
        self.aspect_pixelate_var = tk.BooleanVar(value=False)
        self.aspect_ambient_var = tk.BooleanVar(value=False)
        self.ambient_engine_var = tk.StringVar(value=DEFAULT_AMBIENT_ENGINE)
        self.ambient_engine_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('ambient_engine'))
        self.pad_color_var = tk.StringVar(value=DEFAULT_PAD_COLOR)
        self.video_offset_x_var = tk.StringVar(value=DEFAULT_VIDEO_OFFSET_X)
        self.video_offset_x_var.trace_add('write', lambda *args: self._update_selected_jobs('video_offset_x'))
        self.video_offset_y_var = tk.StringVar(value=DEFAULT_VIDEO_OFFSET_Y)
        self.video_offset_y_var.trace_add('write', lambda *args: self._update_selected_jobs('video_offset_y'))
        self.video_offset_units_var = tk.StringVar(value=DEFAULT_VIDEO_OFFSET_UNITS)
        self.video_offset_units_var.trace_add('write', lambda *args: [
            self._update_video_offset_labels(),
            self._update_selected_jobs('video_offset_units')])
        self.pixelate_multiplier_var = tk.StringVar(value=DEFAULT_PIXELATE_MULTIPLIER)
        self.pixelate_multiplier_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('pixelate_multiplier'))
        self.ambient_spread_var = tk.StringVar(value=DEFAULT_AMBIENT_SPREAD)
        self.ambient_spread_var.trace_add('write', lambda *args: self._update_selected_jobs('ambient_spread'))
        self.pixelate_brightness_var = tk.StringVar(value=DEFAULT_PIXELATE_BRIGHTNESS)
        self.pixelate_brightness_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('pixelate_brightness'))
        self.pixelate_saturation_var = tk.StringVar(value=DEFAULT_PIXELATE_SATURATION)
        self.pixelate_saturation_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('pixelate_saturation'))
        self.blur_sigma_var = tk.StringVar(value=DEFAULT_BLUR_SIGMA)
        self.blur_sigma_var.trace_add('write', lambda *args: self._update_selected_jobs('blur_sigma'))
        self.blur_steps_var = tk.StringVar(value=DEFAULT_BLUR_STEPS)
        self.blur_steps_var.trace_add('write', lambda *args: self._update_selected_jobs('blur_steps'))
        self.horizontal_aspect_var = tk.StringVar(value=DEFAULT_HORIZONTAL_ASPECT)
        self.vertical_aspect_var = tk.StringVar(value=DEFAULT_VERTICAL_ASPECT)
        self.merged_aspect_var = tk.StringVar(value=DEFAULT_HORIZONTAL_ASPECT)
        self.fruc_var = tk.BooleanVar(value=DEFAULT_FRUC)
        self.fruc_fps_var = tk.StringVar(value=DEFAULT_FRUC_FPS)
        self.fruc_fps_var.trace_add('write', lambda *args: self._update_selected_jobs('fruc_fps'))
        self.generate_log_var = tk.BooleanVar(value=False)
        self.close_gui_var = tk.BooleanVar(value=True)
        self.hibernate_when_done_var = tk.BooleanVar(value=False)
        self.burn_subtitles_var = tk.BooleanVar(value=DEFAULT_BURN_SUBTITLES)
        self.override_bitrate_var = tk.BooleanVar(value=False)
        self.manual_bitrate_var = tk.StringVar(value="0")
        self.manual_bitrate_var.trace_add('write', lambda *args: self._update_selected_jobs('manual_bitrate'))
        self.max_size_mb_var = tk.StringVar(value=str(DEFAULT_MAX_SIZE_MB))
        self.max_size_mb_var.trace_add('write', lambda *args: self._update_selected_jobs('max_size_mb'))
        self.max_duration_var = tk.StringVar(value=str(DEFAULT_MAX_DURATION))
        self.max_duration_var.trace_add('write', lambda *args: self._update_selected_jobs('max_duration'))
        self.add_blank_end_var = tk.BooleanVar(value=DEFAULT_ADD_BLANK_END)
        self.add_blank_end_var.trace_add('write', lambda *args: self._update_selected_jobs('add_blank_end'))
        self.blank_end_duration_var = tk.StringVar(value=str(DEFAULT_BLANK_END_DURATION))
        self.blank_end_duration_var.trace_add('write', lambda *args: self._update_selected_jobs('blank_end_duration'))
        self.use_dynaudnorm_var = tk.BooleanVar(value=DEFAULT_USE_DYNAUDNORM)
        self.normalize_audio_var = tk.BooleanVar(value=DEFAULT_NORMALIZE_AUDIO)
        self.loudness_target_var = tk.StringVar(value=DEFAULT_LOUDNESS_TARGET)
        self.loudness_target_var.trace_add('write', lambda *args: self._update_selected_jobs('loudness_target'))
        self.loudness_range_var = tk.StringVar(value=DEFAULT_LOUDNESS_RANGE)
        self.loudness_range_var.trace_add('write', lambda *args: self._update_selected_jobs('loudness_range'))
        self.true_peak_var = tk.StringVar(value=DEFAULT_TRUE_PEAK)
        self.true_peak_var.trace_add('write', lambda *args: self._update_selected_jobs('true_peak'))
        self.dyn_frame_len_var = tk.StringVar(value=DEFAULT_DYNAUDNORM_FRAME_LEN)
        self.dyn_frame_len_var.trace_add('write', lambda *args: self._update_selected_jobs('dyn_frame_len'))
        self.dyn_gauss_win_var = tk.StringVar(value=DEFAULT_DYNAUDNORM_GAUSS_WIN)
        self.dyn_gauss_win_var.trace_add('write', lambda *args: self._update_selected_jobs('dyn_gauss_win'))
        self.dyn_peak_var = tk.StringVar(value=DEFAULT_DYNAUDNORM_PEAK)
        self.dyn_peak_var.trace_add('write', lambda *args: self._update_selected_jobs('dyn_peak'))
        self.dyn_max_gain_var = tk.StringVar(value=DEFAULT_DYNAUDNORM_MAX_GAIN)
        self.dyn_max_gain_var.trace_add('write', lambda *args: self._update_selected_jobs('dyn_max_gain'))
        self.use_loudness_war_var = tk.BooleanVar(value=DEFAULT_USE_LOUDNESS_WAR)
        self.comp_threshold_var = tk.StringVar(value=DEFAULT_COMPRESSOR_THRESHOLD)
        self.comp_threshold_var.trace_add('write', lambda *args: self._update_selected_jobs('comp_threshold'))
        self.comp_ratio_var = tk.StringVar(value=DEFAULT_COMPRESSOR_RATIO)
        self.comp_ratio_var.trace_add('write', lambda *args: self._update_selected_jobs('comp_ratio'))
        self.comp_attack_var = tk.StringVar(value=DEFAULT_COMPRESSOR_ATTACK)
        self.comp_attack_var.trace_add('write', lambda *args: self._update_selected_jobs('comp_attack'))
        self.comp_release_var = tk.StringVar(value=DEFAULT_COMPRESSOR_RELEASE)
        self.comp_release_var.trace_add('write', lambda *args: self._update_selected_jobs('comp_release'))
        self.comp_makeup_var = tk.StringVar(value=DEFAULT_COMPRESSOR_MAKEUP)
        self.comp_makeup_var.trace_add('write', lambda *args: self._update_selected_jobs('comp_makeup'))
        self.limit_limit_var = tk.StringVar(value=DEFAULT_LIMITER_LIMIT)
        self.limit_limit_var.trace_add('write', lambda *args: self._update_selected_jobs('limit_limit'))
        self.measure_loudness_var = tk.BooleanVar(value=DEFAULT_MEASURE_LOUDNESS)

        # === v8.25: per-track loudness scope ===
        self.loudness_apply_mono_var = tk.BooleanVar(value=DEFAULT_LOUDNESS_APPLY_MONO)
        self.loudness_apply_mono_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('loudness_apply_mono'))
        self.loudness_apply_stereo_var = tk.BooleanVar(value=DEFAULT_LOUDNESS_APPLY_STEREO)
        self.loudness_apply_stereo_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('loudness_apply_stereo'))
        self.loudness_apply_surround_51_var = tk.BooleanVar(value=DEFAULT_LOUDNESS_APPLY_SURROUND_51)
        self.loudness_apply_surround_51_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('loudness_apply_surround_51'))
        self.loudness_apply_eclipsa_var = tk.BooleanVar(value=DEFAULT_LOUDNESS_APPLY_ECLIPSA)
        self.loudness_apply_eclipsa_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('loudness_apply_eclipsa'))

        self.nvenc_preset_var = tk.StringVar(value=DEFAULT_NVENC_PRESET)
        self.nvenc_preset_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_preset'))
        self.nvenc_tune_var = tk.StringVar(value=DEFAULT_NVENC_TUNE)
        self.nvenc_tune_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_tune'))
        self.nvenc_profile_sdr_var = tk.StringVar(value=DEFAULT_NVENC_PROFILE_SDR)
        self.nvenc_profile_sdr_var.trace_add('write',
                                             lambda *args: self._update_selected_jobs('nvenc_profile_sdr'))
        self.nvenc_profile_hdr_var = tk.StringVar(value=DEFAULT_NVENC_PROFILE_HDR)
        self.nvenc_profile_hdr_var.trace_add('write',
                                             lambda *args: self._update_selected_jobs('nvenc_profile_hdr'))
        self.nvenc_rc_lookahead_var = tk.StringVar(value=DEFAULT_NVENC_RC_LOOKAHEAD)
        self.nvenc_rc_lookahead_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('nvenc_rc_lookahead'))
        self.nvenc_multipass_var = tk.StringVar(value=DEFAULT_NVENC_MULTIPASS)
        self.nvenc_multipass_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_multipass'))
        self.nvenc_spatial_aq_var = tk.StringVar(value=DEFAULT_NVENC_SPATIAL_AQ)
        self.nvenc_spatial_aq_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_spatial_aq'))
        self.nvenc_temporal_aq_var = tk.StringVar(value=DEFAULT_NVENC_TEMPORAL_AQ)
        self.nvenc_temporal_aq_var.trace_add('write',
                                             lambda *args: self._update_selected_jobs('nvenc_temporal_aq'))
        self.nvenc_bframes_var = tk.StringVar(value=DEFAULT_NVENC_BFRAMES)
        self.nvenc_bframes_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_bframes'))
        self.nvenc_b_ref_mode_var = tk.StringVar(value=DEFAULT_NVENC_B_REF_MODE)
        self.nvenc_b_ref_mode_var.trace_add('write', lambda *args: self._update_selected_jobs('nvenc_b_ref_mode'))
        self.nvenc_intermediate_all_i_var = tk.BooleanVar(value=DEFAULT_NVENC_INTERMEDIATE_ALL_I)
        self.nvenc_intermediate_all_i_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('nvenc_intermediate_all_i'))
        self.nvencc_decode_mode_var = tk.StringVar(value=DEFAULT_NVENCC_DECODE_MODE)
        self.nvencc_decode_mode_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('nvencc_decode_mode'))
        self.nvencc_color_tag_mode_var = tk.StringVar(value=DEFAULT_NVENCC_COLOR_TAG_MODE)
        self.nvencc_color_tag_mode_var.trace_add('write', lambda *args: [
            self._update_selected_jobs('nvencc_color_tag_mode'),
            self._toggle_nvencc_color_mode_controls()])
        self.nvencc_color_prim_var = tk.StringVar(value=DEFAULT_NVENCC_COLOR_PRIM)
        self.nvencc_color_prim_var.trace_add('write',
                                             lambda *args: self._update_selected_jobs('nvencc_color_prim'))
        self.nvencc_color_transfer_var = tk.StringVar(value=DEFAULT_NVENCC_COLOR_TRANSFER)
        self.nvencc_color_transfer_var.trace_add('write',
                                                 lambda *args: self._update_selected_jobs('nvencc_color_transfer'))
        self.nvencc_color_matrix_var = tk.StringVar(value=DEFAULT_NVENCC_COLOR_MATRIX)
        self.nvencc_color_matrix_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('nvencc_color_matrix'))
        self.nvencc_output_depth_var = tk.StringVar(value=DEFAULT_NVENCC_OUTPUT_DEPTH)
        self.nvencc_output_depth_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('nvencc_output_depth'))
        self.nvencc_strict_no_color_tagging_var = tk.BooleanVar(value=DEFAULT_NVENCC_STRICT_NO_COLOR_TAGGING)
        self.nvencc_subburn_shaping_var = tk.StringVar(value=DEFAULT_NVENCC_SUBBURN_SHAPING)
        self.nvencc_subburn_shaping_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('nvencc_subburn_shaping'))
        self.nvencc_subburn_brightness_var = tk.StringVar(value=DEFAULT_NVENCC_SUBBURN_BRIGHTNESS)
        self.nvencc_subburn_brightness_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('nvencc_subburn_brightness'))
        self.nvencc_subburn_contrast_var = tk.StringVar(value=DEFAULT_NVENCC_SUBBURN_CONTRAST)
        self.nvencc_subburn_contrast_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('nvencc_subburn_contrast'))
        self.nvencc_subburn_transparency_var = tk.StringVar(value=DEFAULT_NVENCC_SUBBURN_TRANSPARENCY)
        self.nvencc_subburn_transparency_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('nvencc_subburn_transparency'))
        self.nvencc_subburn_ts_offset_var = tk.StringVar(value=DEFAULT_NVENCC_SUBBURN_TS_OFFSET)
        self.nvencc_subburn_ts_offset_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('nvencc_subburn_ts_offset'))
        self.ffmpeg_threads_var = tk.StringVar(value=DEFAULT_FFMPEG_THREADS)
        self.ffmpeg_threads_var.trace_add('write', lambda *args: self._update_selected_jobs('ffmpeg_threads'))
        self.ffmpeg_priority_var = tk.StringVar(value=DEFAULT_FFMPEG_PRIORITY)
        self.ffmpeg_priority_var.trace_add('write', lambda *args: self._update_selected_jobs('ffmpeg_priority'))

        self.encoder_family_var = tk.StringVar(value=DEFAULT_ENCODER_FAMILY)
        self.encoder_family_var.trace_add('write', lambda *args: [
            self._update_selected_jobs('encoder_family'),
            self._toggle_encoder_family_ui(),
            self._apply_backend_constraints(),
            self._update_chroma_options()])
        self.cpu_x264_preset_var = tk.StringVar(value=DEFAULT_CPU_X264_PRESET)
        self.cpu_x264_preset_var.trace_add('write', lambda *args: self._update_selected_jobs('cpu_x264_preset'))
        self.cpu_x265_preset_var = tk.StringVar(value=DEFAULT_CPU_X265_PRESET)
        self.cpu_x265_preset_var.trace_add('write', lambda *args: self._update_selected_jobs('cpu_x265_preset'))
        self.cpu_svtav1_preset_var = tk.StringVar(value=DEFAULT_CPU_SVTAV1_PRESET)
        self.cpu_svtav1_preset_var.trace_add('write', lambda *args: self._update_selected_jobs('cpu_svtav1_preset'))
        self.cpu_crf_var = tk.StringVar(value=DEFAULT_CPU_CRF)
        self.cpu_crf_var.trace_add('write', lambda *args: self._update_selected_jobs('cpu_crf'))

        self.sofa_file_var = tk.StringVar(value=DEFAULT_SOFA_PATH)
        self.sofa_file_var.trace_add('write', lambda *args: self._update_selected_jobs('sofa_file'))
        self.sofa_gain_var = tk.StringVar(value=DEFAULT_SOFA_GAIN)
        self.sofa_gain_var.trace_add('write', lambda *args: self._update_selected_jobs('sofa_gain'))
        self.sofa_normalize_var = tk.BooleanVar(value=DEFAULT_SOFA_NORMALIZE)
        self.sofa_normalize_var.trace_add('write', lambda *args: self._update_selected_jobs('sofa_normalize'))
        self.sofa_limiter_var = tk.BooleanVar(value=DEFAULT_SOFA_LIMITER)
        self.sofa_limiter_var.trace_add('write', lambda *args: self._update_selected_jobs('sofa_limiter'))
        self.sofa_limiter_limit_var = tk.StringVar(value=DEFAULT_SOFA_LIMITER_LIMIT)
        self.sofa_limiter_limit_var.trace_add('write', lambda *args: self._update_selected_jobs('sofa_limiter_limit'))
        self._sofa_speaker_defaults = self._parse_sofa_speakers(DEFAULT_SOFA_SPEAKERS)

        self.sofa_spk_vars = {}
        for name in SOFA_SPEAKER_ORDER:
            default = self._sofa_speaker_defaults.get(name, DEFAULT_SOFA_SPEAKER_AZIMUTHS[name])
            v = tk.StringVar(value=default)
            self.sofa_spk_vars[name] = v
            v.trace_add('write', lambda *a: self._update_selected_jobs('sofa_speakers'))
        self.sofa_spk_fl_var  = self.sofa_spk_vars["FL"]
        self.sofa_spk_fc_var  = self.sofa_spk_vars["FC"]
        self.sofa_spk_fr_var  = self.sofa_spk_vars["FR"]
        self.sofa_spk_sl_var  = self.sofa_spk_vars["SL"]
        self.sofa_spk_sr_var  = self.sofa_spk_vars["SR"]
        self.sofa_spk_bl_var  = self.sofa_spk_vars["BL"]
        self.sofa_spk_bc_var  = self.sofa_spk_vars["BC"]
        self.sofa_spk_br_var  = self.sofa_spk_vars["BR"]
        self.sofa_spk_lfe_var = self.sofa_spk_vars["LFE"]
        self.sofa_spk_tfl_var = self.sofa_spk_vars["TFL"]
        self.sofa_spk_tfc_var = self.sofa_spk_vars["TFC"]
        self.sofa_spk_tfr_var = self.sofa_spk_vars["TFR"]
        self.sofa_spk_tbl_var = self.sofa_spk_vars["TBL"]
        self.sofa_spk_tbc_var = self.sofa_spk_vars["TBC"]
        self.sofa_spk_tbr_var = self.sofa_spk_vars["TBR"]

        self.audio_delivery_target_var = tk.StringVar(value=DELIVERY_TARGET_CUSTOM)
        self.audio_delivery_target_var.trace_add('write', lambda *a: [
            self._on_delivery_target_changed(),
            self._update_selected_jobs('audio_delivery_target')])

        self.lut_file_var = tk.StringVar(value=DEFAULT_LUT_PATH)
        self.lut_file_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('lut_file'))
        self.hdr_to_sdr_lut_var = tk.BooleanVar(value=DEFAULT_HDR_TO_SDR_LUT)
        self.hdr_to_sdr_lut_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('hdr_to_sdr_lut'))
        self.hdr_embed_lut_var = tk.BooleanVar(value=DEFAULT_HDR_EMBED_LUT)
        self.hdr_embed_lut_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('hdr_embed_lut'))
        self.hdr_lut_file_var = tk.StringVar(value=DEFAULT_HDR_LUT_PATH)
        self.hdr_lut_file_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('hdr_lut_file'))
        self.dovi_mastering_id_var = tk.StringVar(value=DEFAULT_DOVI_MASTERING_ID)
        self.dovi_mastering_id_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('dovi_mastering_id'))
        self.dovi_analysis_tuning_var = tk.StringVar(value=DEFAULT_DOVI_ANALYSIS_TUNING)
        self.dovi_analysis_tuning_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('dovi_analysis_tuning'))
        self.dovi_keep_xml_var = tk.BooleanVar(value=DEFAULT_DOVI_KEEP_XML)
        self.dovi_keep_xml_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('dovi_keep_xml'))
        self._dovi_combo_populated = False
        self.sdr_to_hdr_var = tk.BooleanVar(value=DEFAULT_SDR_TO_HDR)
        self.sdr_to_hdr_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('sdr_to_hdr'))
        self.truehdr_pipeline_var = tk.StringVar(value=DEFAULT_TRUEHDR_PIPELINE)
        self.truehdr_pipeline_var.trace_add(
            'write', lambda *a: (self._refresh_sdr_to_hdr_state(), self._update_selected_jobs('truehdr_pipeline')))
        self.sdr_to_hdr_res_var = tk.StringVar(value=DEFAULT_SDR_TO_HDR_WORKING_RES)
        self.sdr_to_hdr_res_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('sdr_to_hdr_working_res'))
        self.truehdr_contrast_var = tk.StringVar(value=DEFAULT_TRUEHDR_CONTRAST)
        self.truehdr_contrast_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('truehdr_contrast'))
        self.truehdr_saturation_var = tk.StringVar(value=DEFAULT_TRUEHDR_SATURATION)
        self.truehdr_saturation_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('truehdr_saturation'))
        self.truehdr_middlegray_var = tk.StringVar(value=DEFAULT_TRUEHDR_MIDDLEGRAY)
        self.truehdr_middlegray_var.trace_add(
            'write', lambda *a: self._update_selected_jobs('truehdr_middlegray'))
        self.status_var = tk.StringVar(value="Ready")
        self.hybrid_layout_var = tk.StringVar(value=DEFAULT_HYBRID_LAYOUT)
        self.hybrid_layout_var.trace_add('write', lambda *args: (
            self._update_hybrid_ui_labels(), self._update_selected_jobs('hybrid_layout')))
        self.hybrid_swap_sources_var = tk.BooleanVar(value=DEFAULT_HYBRID_SWAP_SOURCES)
        self.hybrid_swap_sources_var.trace_add('write', lambda *args: (
            self._update_hybrid_ui_labels(), self._update_selected_jobs('hybrid_swap_sources')))
        self.hybrid_block_offset_units_var = tk.StringVar(
            value=DEFAULT_HYBRID_BLOCK_OFFSET_UNITS)
        self.hybrid_block_offset_units_var.trace_add(
            'write', lambda *args: self._update_selected_jobs(
                'hybrid_block_offset_units'))
        self.hybrid_top_aspect_var = tk.StringVar(value="16:9")
        self.hybrid_top_aspect_choice_var = tk.StringVar(value="16:9")
        self.hybrid_top_custom_aspect_var = tk.StringVar(value="2.35:1")
        self.hybrid_top_mode_var = tk.StringVar(value=DEFAULT_HYBRID_TOP_MODE)
        self.hybrid_top_offset_x_var = tk.StringVar(value=DEFAULT_HYBRID_TOP_OFFSET_X)
        self.hybrid_top_offset_x_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_top_offset_x'))
        self.hybrid_top_offset_y_var = tk.StringVar(value=DEFAULT_HYBRID_TOP_OFFSET_Y)
        self.hybrid_top_offset_y_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_top_offset_y'))
        self.hybrid_top_zoom_var = tk.StringVar(value=DEFAULT_HYBRID_TOP_ZOOM)
        self.hybrid_top_zoom_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_top_zoom'))
        self.hybrid_top_pad_color_var = tk.StringVar(value=DEFAULT_HYBRID_TOP_PAD_COLOR)
        self.hybrid_top_pad_color_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_top_pad_color'))
        self.hybrid_top_path_var = tk.StringVar(value="")
        self.hybrid_top_path_var.trace_add('write', lambda *args: self._update_selected_jobs('hybrid_top_path'))
        self.hybrid_bottom_aspect_var = tk.StringVar(value="4:5")
        self.hybrid_bottom_aspect_choice_var = tk.StringVar(value="4:5")
        self.hybrid_bottom_custom_aspect_var = tk.StringVar(value="2.35:1")
        self.hybrid_bottom_mode_var = tk.StringVar(value=DEFAULT_HYBRID_BOTTOM_MODE)
        self.hybrid_bottom_offset_x_var = tk.StringVar(value=DEFAULT_HYBRID_BOTTOM_OFFSET_X)
        self.hybrid_bottom_offset_x_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_bottom_offset_x'))
        self.hybrid_bottom_offset_y_var = tk.StringVar(value=DEFAULT_HYBRID_BOTTOM_OFFSET_Y)
        self.hybrid_bottom_offset_y_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_bottom_offset_y'))
        self.hybrid_bottom_zoom_var = tk.StringVar(value=DEFAULT_HYBRID_BOTTOM_ZOOM)
        self.hybrid_bottom_zoom_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_bottom_zoom'))
        self.hybrid_bottom_pad_color_var = tk.StringVar(value=DEFAULT_HYBRID_BOTTOM_PAD_COLOR)
        self.hybrid_bottom_pad_color_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_bottom_pad_color'))
        self.hybrid_bottom_path_var = tk.StringVar(value="")
        self.hybrid_bottom_path_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('hybrid_bottom_path'))
        self.hybrid_composite_pad_var = tk.BooleanVar(value=DEFAULT_HYBRID_COMPOSITE_PAD)
        self.hybrid_composite_pad_var.trace_add('write', lambda *args: (
            self._update_hybrid_block_states(),
            self._update_selected_jobs('hybrid_composite_pad')))
        self.hybrid_composite_pad_color_var = tk.StringVar(
            value=DEFAULT_HYBRID_COMPOSITE_PAD_COLOR)
        self.hybrid_composite_pad_color_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_composite_pad_color'))
        self.hybrid_composite_pad_anchor_var = tk.StringVar(
            value=DEFAULT_HYBRID_COMPOSITE_PAD_ANCHOR)
        self.hybrid_composite_pad_anchor_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_composite_pad_anchor'))
        self.hybrid_composite_offset_units_var = tk.StringVar(
            value=DEFAULT_HYBRID_COMPOSITE_OFFSET_UNITS)
        self.hybrid_composite_offset_units_var.trace_add(
            'write', lambda *args: (self._update_composite_offset_labels(),
                                    self._update_selected_jobs(
                                        'hybrid_composite_offset_units')))
        self.hybrid_composite_offset_x_var = tk.StringVar(
            value=DEFAULT_HYBRID_COMPOSITE_OFFSET_X)
        self.hybrid_composite_offset_x_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_composite_offset_x'))
        self.hybrid_composite_offset_y_var = tk.StringVar(
            value=DEFAULT_HYBRID_COMPOSITE_OFFSET_Y)
        self.hybrid_composite_offset_y_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('hybrid_composite_offset_y'))
        self.hybrid_top_suffix_var = tk.StringVar(value="-top")
        self.hybrid_top_suffix_var.trace_add('write',
                                             lambda *args: self._update_selected_jobs('hybrid_top_suffix'))
        self.hybrid_bot_suffix_var = tk.StringVar(value="-bot")
        self.hybrid_bot_suffix_var.trace_add('write', lambda *args: self._update_selected_jobs('hybrid_bot_suffix'))
        self.subtitle_font_var = tk.StringVar(value=DEFAULT_SUBTITLE_FONT)
        self.language_font_overrides = copy.deepcopy(DEFAULT_LANGUAGE_FONT_OVERRIDES)
        self.subtitle_font_size_var = tk.StringVar(value=DEFAULT_SUBTITLE_FONT_SIZE)
        self.subtitle_font_size_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('subtitle_font_size'))
        self.subtitle_spacing_var = tk.StringVar(value=DEFAULT_SUBTITLE_SPACING)
        self.subtitle_spacing_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_spacing'))
        self.subtitle_line_spacing_var = tk.StringVar(value=DEFAULT_SUBTITLE_LINE_SPACING)
        self.subtitle_line_spacing_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('subtitle_line_spacing'))
        self.subtitle_alignment_var = tk.StringVar(value=DEFAULT_SUBTITLE_ALIGNMENT)
        self.subtitle_pipeline_var = tk.StringVar(value=DEFAULT_SUBTITLE_PIPELINE)
        self.subtitle_pipeline_var.trace_add(
            'write', lambda *args: (self.update_subtitle_pipeline_ui(),
                                    self._update_selected_jobs('subtitle_pipeline')))
        self.subtitle_check_font_compatibility_var = tk.BooleanVar(value=DEFAULT_SUBTITLE_CHECK_FONT_COMPATIBILITY)
        self.subtitle_check_font_compatibility_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('subtitle_check_font_compatibility'))
        self.subtitle_bold_var = tk.BooleanVar(value=DEFAULT_SUBTITLE_BOLD)
        self.subtitle_italic_var = tk.BooleanVar(value=DEFAULT_SUBTITLE_ITALIC)
        self.subtitle_underline_var = tk.BooleanVar(value=DEFAULT_SUBTITLE_UNDERLINE)
        self.subtitle_margin_v_var = tk.StringVar(value=DEFAULT_SUBTITLE_MARGIN_V)
        self.subtitle_margin_v_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_margin_v'))
        self.subtitle_margin_l_var = tk.StringVar(value=DEFAULT_SUBTITLE_MARGIN_L)
        self.subtitle_margin_l_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_margin_l'))
        self.subtitle_margin_r_var = tk.StringVar(value=DEFAULT_SUBTITLE_MARGIN_R)
        self.subtitle_margin_r_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_margin_r'))
        self.subtitle_seam_h_offset_var = tk.StringVar(value=DEFAULT_SUBTITLE_SEAM_H_OFFSET)
        self.subtitle_seam_h_offset_var.trace_add('write',
                                                  lambda *args: self._update_selected_jobs('subtitle_seam_h_offset'))
        self.subtitle_seam_v_offset_var = tk.StringVar(value=DEFAULT_SUBTITLE_SEAM_V_OFFSET)
        self.subtitle_seam_v_offset_var.trace_add('write',
                                                  lambda *args: self._update_selected_jobs('subtitle_seam_v_offset'))
        self.fill_color_var = tk.StringVar(value=DEFAULT_FILL_COLOR)
        self.fill_alpha_var = tk.IntVar(value=DEFAULT_FILL_ALPHA)
        self.outline_color_var = tk.StringVar(value=DEFAULT_OUTLINE_COLOR)
        self.outline_alpha_var = tk.IntVar(value=DEFAULT_OUTLINE_ALPHA)
        self.outline_width_var = tk.StringVar(value=DEFAULT_OUTLINE_WIDTH)
        self.outline_width_var.trace_add('write', lambda *args: self._update_selected_jobs('outline_width'))
        self.shadow_color_var = tk.StringVar(value=DEFAULT_SHADOW_COLOR)
        self.shadow_alpha_var = tk.IntVar(value=DEFAULT_SHADOW_ALPHA)
        self.shadow_offset_x_var = tk.StringVar(value=DEFAULT_SHADOW_OFFSET_X)
        self.shadow_offset_x_var.trace_add('write', lambda *args: self._update_selected_jobs('shadow_offset_x'))
        self.shadow_offset_y_var = tk.StringVar(value=DEFAULT_SHADOW_OFFSET_Y)
        self.shadow_offset_y_var.trace_add('write', lambda *args: self._update_selected_jobs('shadow_offset_y'))
        self.shadow_blur_var = tk.StringVar(value=DEFAULT_SHADOW_BLUR)
        self.shadow_blur_var.trace_add('write', lambda *args: self._update_selected_jobs('shadow_blur'))
        self.shadow_blur_only_var = tk.BooleanVar(value=DEFAULT_SHADOW_BLUR_ONLY)
        self.shadow_blur_only_var.trace_add('write', lambda *args: self._update_selected_jobs('shadow_blur_only'))
        self.shadow_spread_var = tk.StringVar(value=DEFAULT_SHADOW_SPREAD)
        self.shadow_spread_var.trace_add('write', lambda *args: self._update_selected_jobs('shadow_spread'))
        self.shadow_blur_mode_var = tk.StringVar(value=DEFAULT_SHADOW_BLUR_MODE)
        self.shadow_blur_mode_var.trace_add('write', lambda *args: self._update_selected_jobs('shadow_blur_mode'))
        self.subtitle_border_style_var = tk.StringVar(value="1 - Drop Shadow")
        self.subtitle_border_style_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_border_style'))
        self.subtitle_bg_enabled_var = tk.BooleanVar(value=DEFAULT_SUBTITLE_BG_ENABLED)
        self.subtitle_bg_mode_var = tk.StringVar(value=DEFAULT_SUBTITLE_BG_MODE)
        self.subtitle_bg_color_var = tk.StringVar(value=DEFAULT_SUBTITLE_BG_COLOR)
        self.subtitle_bg_alpha_var = tk.IntVar(value=DEFAULT_SUBTITLE_BG_ALPHA)
        self.subtitle_bg_radius_var = tk.StringVar(value=DEFAULT_SUBTITLE_BG_RADIUS)
        self.subtitle_bg_radius_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_bg_radius'))
        self.subtitle_bg_pad_x_var = tk.StringVar(value=DEFAULT_SUBTITLE_BG_PAD_X)
        self.subtitle_bg_pad_x_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_bg_pad_x'))
        self.subtitle_bg_pad_y_var = tk.StringVar(value=DEFAULT_SUBTITLE_BG_PAD_Y)
        self.subtitle_bg_pad_y_var.trace_add('write', lambda *args: self._update_selected_jobs('subtitle_bg_pad_y'))
        self.reformat_subtitles_var = tk.BooleanVar(value=DEFAULT_REFORMAT_SUBTITLES)
        self.wrap_limit_var = tk.StringVar(value=DEFAULT_WRAP_LIMIT)
        self.wrap_limit_var.trace_add('write', lambda *args: self._update_selected_jobs('wrap_limit'))
        self.wrap_limit_entry = None
        self.multiline_wrap_var = tk.BooleanVar(value=False)
        self.multiline_wrap_var.trace_add('write',
                                          lambda *args: self._update_selected_jobs('preserve_multiline_subs'))
        self.subtitle_max_lines_var = tk.StringVar(value=DEFAULT_SUBTITLE_MAX_LINES)
        self.subtitle_max_lines_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('subtitle_max_lines'))
        self.last_standard_alignment = tk.StringVar(value=DEFAULT_SUBTITLE_ALIGNMENT)
        self.subtitle_path_var = tk.StringVar(value="")
        self._suppress_subtitle_path_trace = False
        self.subtitle_path_var.trace_add('write', lambda *args: self._on_subtitle_path_change())

        self.title_burn_var = tk.BooleanVar(value=DEFAULT_TITLE_BURN_ENABLED)
        self.title_json_suffix_var = tk.StringVar(value=DEFAULT_TITLE_JSON_SUFFIX)
        self.title_json_suffix_var.trace_add('write', lambda *args: self._update_selected_jobs('title_json_suffix'))
        self.title_remove_hashtags_var = tk.BooleanVar(value=DEFAULT_TITLE_REMOVE_HASHTAGS)
        self.title_enable_emoji_var = tk.BooleanVar(value=DEFAULT_TITLE_ENABLE_EMOJI)
        self.title_autodetect_var = tk.BooleanVar(value=DEFAULT_TITLE_AUTODETECT)
        self.title_override_var = tk.StringVar(value=DEFAULT_TITLE_OVERRIDE_TEXT)
        self._suppress_title_manual_mark = False
        self.title_override_var.trace_add('write', lambda *args: self._on_title_override_edit())
        self.title_fallback_var = tk.StringVar(value=DEFAULT_TITLE_FALLBACK_TEXT)
        self.title_fallback_var.trace_add('write', lambda *args: self._update_selected_jobs('title_fallback_text'))
        self.title_start_time_var = tk.StringVar(value=DEFAULT_TITLE_START_TIME)
        self.title_start_time_var.trace_add('write', lambda *args: self._update_selected_jobs('title_start_time'))
        self.title_end_time_var = tk.StringVar(value=DEFAULT_TITLE_END_TIME)
        self.title_end_time_var.trace_add('write', lambda *args: self._update_selected_jobs('title_end_time'))
        self.title_font_var = tk.StringVar(value=DEFAULT_TITLE_FONT)
        self.title_language_font_overrides = copy.deepcopy(DEFAULT_TITLE_LANGUAGE_FONT_OVERRIDES)
        self.title_check_font_compatibility_var = tk.BooleanVar(value=DEFAULT_TITLE_CHECK_FONT_COMPATIBILITY)
        self.title_check_font_compatibility_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('title_check_font_compatibility'))
        self.title_font_size_var = tk.StringVar(value=DEFAULT_TITLE_FONT_SIZE)
        self.title_font_size_var.trace_add('write', lambda *args: self._update_selected_jobs('title_font_size'))
        self.title_spacing_var = tk.StringVar(value=DEFAULT_TITLE_SPACING)
        self.title_spacing_var.trace_add('write', lambda *args: self._update_selected_jobs('title_spacing'))
        self.title_line_spacing_var = tk.StringVar(value=DEFAULT_TITLE_LINE_SPACING)
        self.title_line_spacing_var.trace_add('write',
                                              lambda *args: self._update_selected_jobs('title_line_spacing'))
        self.title_reformat_var = tk.BooleanVar(value=DEFAULT_TITLE_REFORMAT)
        self.title_reformat_var.trace_add('write', lambda *args: self._update_selected_jobs('title_reformat'))
        self.title_wrap_limit_var = tk.StringVar(value=DEFAULT_TITLE_WRAP_LIMIT)
        self.title_wrap_limit_var.trace_add('write', lambda *args: self._update_selected_jobs('title_wrap_limit'))
        self.title_preserve_line_breaks_var = tk.BooleanVar(value=DEFAULT_TITLE_PRESERVE_LINE_BREAKS)
        self.title_preserve_line_breaks_var.trace_add('write',
                                                      lambda *args: self._update_selected_jobs('title_preserve_line_breaks'))
        self.title_max_lines_var = tk.StringVar(value=DEFAULT_TITLE_MAX_LINES)
        self.title_max_lines_var.trace_add('write',
                                           lambda *args: self._update_selected_jobs('title_max_lines'))
        self.title_bold_var = tk.BooleanVar(value=DEFAULT_TITLE_BOLD)
        self.title_italic_var = tk.BooleanVar(value=DEFAULT_TITLE_ITALIC)
        self.title_underline_var = tk.BooleanVar(value=DEFAULT_TITLE_UNDERLINE)
        self.title_alignment_var = tk.StringVar(value=DEFAULT_TITLE_ALIGNMENT)
        self.title_margin_v_var = tk.StringVar(value=DEFAULT_TITLE_MARGIN_V)
        self.title_margin_v_var.trace_add('write', lambda *args: self._update_selected_jobs('title_margin_v'))
        self.title_margin_l_var = tk.StringVar(value=DEFAULT_TITLE_MARGIN_L)
        self.title_margin_l_var.trace_add('write', lambda *args: self._update_selected_jobs('title_margin_l'))
        self.title_margin_r_var = tk.StringVar(value=DEFAULT_TITLE_MARGIN_R)
        self.title_margin_r_var.trace_add('write', lambda *args: self._update_selected_jobs('title_margin_r'))
        self.title_seam_h_offset_var = tk.StringVar(value=DEFAULT_TITLE_SEAM_H_OFFSET)
        self.title_seam_h_offset_var.trace_add('write',
                                                  lambda *args: self._update_selected_jobs('title_seam_h_offset'))
        self.title_seam_v_offset_var = tk.StringVar(value=DEFAULT_TITLE_SEAM_V_OFFSET)
        self.title_seam_v_offset_var.trace_add('write',
                                                  lambda *args: self._update_selected_jobs('title_seam_v_offset'))
        self.title_fill_color_var = tk.StringVar(value=DEFAULT_TITLE_FILL_COLOR)
        self.title_fill_alpha_var = tk.IntVar(value=DEFAULT_TITLE_FILL_ALPHA)
        self.title_outline_color_var = tk.StringVar(value=DEFAULT_TITLE_OUTLINE_COLOR)
        self.title_outline_alpha_var = tk.IntVar(value=DEFAULT_TITLE_OUTLINE_ALPHA)
        self.title_outline_width_var = tk.StringVar(value=DEFAULT_TITLE_OUTLINE_WIDTH)
        self.title_outline_width_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('title_outline_width'))
        self.title_shadow_color_var = tk.StringVar(value=DEFAULT_TITLE_SHADOW_COLOR)
        self.title_shadow_alpha_var = tk.IntVar(value=DEFAULT_TITLE_SHADOW_ALPHA)
        self.title_shadow_offset_x_var = tk.StringVar(value=DEFAULT_TITLE_SHADOW_OFFSET_X)
        self.title_shadow_offset_x_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('title_shadow_offset_x'))
        self.title_shadow_offset_y_var = tk.StringVar(value=DEFAULT_TITLE_SHADOW_OFFSET_Y)
        self.title_shadow_offset_y_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('title_shadow_offset_y'))
        self.title_shadow_blur_var = tk.StringVar(value=DEFAULT_TITLE_SHADOW_BLUR)
        self.title_shadow_blur_var.trace_add('write',
                                             lambda *args: self._update_selected_jobs('title_shadow_blur'))
        self.title_shadow_blur_only_var = tk.BooleanVar(value=DEFAULT_TITLE_SHADOW_BLUR_ONLY)
        self.title_shadow_blur_only_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('title_shadow_blur_only'))
        self.title_shadow_spread_var = tk.StringVar(value=DEFAULT_TITLE_SHADOW_SPREAD)
        self.title_shadow_spread_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('title_shadow_spread'))
        self.title_shadow_blur_mode_var = tk.StringVar(value=DEFAULT_TITLE_SHADOW_BLUR_MODE)
        self.title_shadow_blur_mode_var.trace_add(
            'write', lambda *args: self._update_selected_jobs('title_shadow_blur_mode'))
        self.title_border_style_var = tk.StringVar(value="1 - Drop Shadow")
        self.title_border_style_var.trace_add('write', lambda *args: self._update_selected_jobs('title_border_style'))
        self.title_bg_enabled_var = tk.BooleanVar(value=DEFAULT_TITLE_BG_ENABLED)
        self.title_bg_mode_var = tk.StringVar(value=DEFAULT_TITLE_BG_MODE)
        self.title_bg_color_var = tk.StringVar(value=DEFAULT_TITLE_BG_COLOR)
        self.title_bg_alpha_var = tk.IntVar(value=DEFAULT_TITLE_BG_ALPHA)
        self.title_bg_radius_var = tk.StringVar(value=DEFAULT_TITLE_BG_RADIUS)
        self.title_bg_radius_var.trace_add('write', lambda *args: self._update_selected_jobs('title_bg_radius'))
        self.title_bg_pad_x_var = tk.StringVar(value=DEFAULT_TITLE_BG_PAD_X)
        self.title_bg_pad_x_var.trace_add('write', lambda *args: self._update_selected_jobs('title_bg_pad_x'))
        self.title_bg_pad_y_var = tk.StringVar(value=DEFAULT_TITLE_BG_PAD_Y)
        self.title_bg_pad_y_var.trace_add('write', lambda *args: self._update_selected_jobs('title_bg_pad_y'))

        self.use_sharpening_var = tk.BooleanVar(value=DEFAULT_USE_SHARPENING)
        self.ffmpeg_denoise_vulkan_var = tk.BooleanVar(value=DEFAULT_FFMPEG_DENOISE_VULKAN)
        self.sharpening_algo_var = tk.StringVar(value=DEFAULT_SHARPENING_ALGO)
        self.sharpening_strength_var = tk.StringVar(value=DEFAULT_SHARPENING_STRENGTH)
        self.sharpening_strength_var.trace_add('write',
                                               lambda *args: self._update_selected_jobs('sharpening_strength'))

        self.audio_mono_var = tk.BooleanVar(value=DEFAULT_AUDIO_MONO)
        self.audio_stereo_downmix_var = tk.BooleanVar(value=DEFAULT_AUDIO_STEREO_DOWNMIX)
        self.audio_stereo_sofalizer_var = tk.BooleanVar(value=DEFAULT_AUDIO_STEREO_SOFALIZER)
        self.audio_surround_51_var = tk.BooleanVar(value=DEFAULT_AUDIO_SURROUND_51)
        self.audio_passthrough_var = tk.BooleanVar(value=DEFAULT_AUDIO_PASSTHROUGH)

        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind("<<Drop>>", self.handle_file_drop)
        self.setup_gui()
        if initial_files:
            self.process_added_files(initial_files)

    def setup_gui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.grid(row=0, column=0, sticky="nsew")
        input_frame = ttk.Frame(main_pane, padding=5)
        main_pane.add(input_frame, weight=1)
        right_pane_frame = ttk.Frame(main_pane)
        main_pane.add(right_pane_frame, weight=2)
        self.setup_presets_ui(right_pane_frame)
        right_pane_frame.rowconfigure(1, weight=1)
        right_pane_frame.columnconfigure(0, weight=1)
        settings_notebook = ttk.Notebook(right_pane_frame)
        settings_notebook.pack(fill='both', expand=True, pady=(5, 0))
        bottom_frame = ttk.Frame(self.root)
        bottom_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        button_frame = ttk.Frame(bottom_frame)
        button_frame.pack(side=tk.TOP, fill=tk.X, expand=True, padx=10, pady=(5, 2))
        self.progress_bar = ttk.Progressbar(bottom_frame, orient=tk.HORIZONTAL, length=100, mode='determinate')
        self.progress_bar.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(0, 2))
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.grid(row=3, column=0, columnspan=2, sticky="ew", padx=5, pady=2)

        self.setup_input_pane(input_frame)
        self.video_tab = ScrollableFrame(settings_notebook, padding=10)
        self.audio_tab = ScrollableFrame(settings_notebook, padding=10)
        self.loudness_tab = ScrollableFrame(settings_notebook, padding=10)
        self.title_tab = ScrollableFrame(settings_notebook, padding=10)
        self.subtitle_tab = ScrollableFrame(settings_notebook, padding=10)
        self.encoder_tab = ScrollableFrame(settings_notebook, padding=10)
        self.output_tab = ScrollableFrame(settings_notebook, padding=10)
        settings_notebook.add(self.video_tab, text="Video")
        settings_notebook.add(self.audio_tab, text="Audio")
        settings_notebook.add(self.loudness_tab, text="Loudness")
        settings_notebook.add(self.title_tab, text="Title")
        settings_notebook.add(self.subtitle_tab, text="Subtitles")
        settings_notebook.add(self.encoder_tab, text="Encoder")
        settings_notebook.add(self.output_tab, text="Output")
        self.setup_video_tab(self.video_tab.scrollable_window)
        self.setup_audio_tab(self.audio_tab.scrollable_window)
        self.setup_loudness_tab(self.loudness_tab.scrollable_window)
        self.setup_title_tab(self.title_tab.scrollable_window)
        self.setup_subtitle_tab(self.subtitle_tab.scrollable_window)
        self.setup_encoder_tab(self.encoder_tab.scrollable_window)
        self.setup_output_tab(self.output_tab.scrollable_window)
        apply_frame = ttk.Frame(right_pane_frame)
        apply_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=5, padx=5)
        ttk.Button(apply_frame, text="Apply Preset & Settings to Selected Jobs",
                   command=self.apply_preset_settings_to_selected).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        ttk.Button(apply_frame, text="Apply to ALL Jobs",
                   command=self.apply_preset_settings_to_all).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        self.setup_button_row(button_frame)
        self._toggle_orientation_options()
        self._toggle_upscale_options()
        self._update_upscale_algo_options()
        self._toggle_superres_options()
        self._toggle_nvencc_color_mode_controls()
        self._apply_backend_constraints()
        self._toggle_audio_norm_options()
        self._update_audio_options_ui()
        self._on_delivery_target_changed()
        self._update_codec_options(show_message=False)
        self._update_bitrate_display()
        self._update_chroma_options()
        self._update_color_preset_options()
        if self.current_preset_var.get():
            self.load_preset_to_gui(self.current_preset_var.get())
        # v8.59: arm the idle label re-assert now that a preset has been
        # loaded, so every labelled combobox shows its descriptive text.
        self._start_combo_label_watch()

    def _on_chroma_var_changed(self, *args):
        self._sync_chroma_display()
        self._update_selected_jobs('chroma_subsampling')

    def _sync_chroma_display(self, *args):
        if not hasattr(self, "chroma_combo"):
            return
        code = _normalize_chroma_code(self.chroma_subsampling_var.get())
        display = CHROMA_DISPLAY_MAP.get(code, CHROMA_DISPLAY_MAP["420"])
        if self.chroma_combo.get() != display:
            self.chroma_combo.set(display)

    def _on_chroma_selected(self, event=None):
        if not hasattr(self, "chroma_combo"):
            return
        display = self.chroma_combo.get()
        code = CHROMA_VALUE_MAP.get(display, "420")
        if code != self.chroma_subsampling_var.get():
            self.chroma_subsampling_var.set(code)

    def _get_effective_chroma(self):
        family = self.encoder_family_var.get()
        codec = self.video_codec_var.get()
        backend = self.encoder_backend_var.get()
        chroma = _normalize_chroma_code(self.chroma_subsampling_var.get())
        if family == "nvenc":
            return "420"
        if backend in ("nvencc_with_ffmpeg", "nvencc_only", "nvencc_video_with_ffmpeg_audio"):
            return "420"
        if codec == "av1":
            return "420"
        return chroma

    def _update_chroma_options(self):
        if not hasattr(self, "chroma_combo"):
            return
        family = self.encoder_family_var.get()
        codec = self.video_codec_var.get()
        backend = self.encoder_backend_var.get()
        lock_420 = (family == "nvenc" or codec == "av1" or
                    backend in ("nvencc_with_ffmpeg", "nvencc_only", "nvencc_video_with_ffmpeg_audio"))
        if lock_420:
            if _normalize_chroma_code(self.chroma_subsampling_var.get()) != "420":
                self.chroma_subsampling_var.set("420")
            self.chroma_combo.config(values=[CHROMA_DISPLAY_MAP["420"]], state="disabled")
        else:
            code = _normalize_chroma_code(self.chroma_subsampling_var.get())
            if code != self.chroma_subsampling_var.get():
                self.chroma_subsampling_var.set(code)
            self.chroma_combo.config(values=CHROMA_LABELS, state="readonly")
        self._sync_chroma_display()

    def _update_color_preset_options(self):
        if not hasattr(self, "color_preset_combo"):
            return
        _s2h_on = hasattr(self, "sdr_to_hdr_var") and self.sdr_to_hdr_var.get()
        if self.output_format_var.get() == "dolby_vision":
            if _s2h_on:
                values = [COLOR_PRESET_LOOKUP["dolby_vision_pq"]["label"]]
                self.color_preset_hdr_var.set("dolby_vision_pq")
            else:
                values = [
                    COLOR_PRESET_LOOKUP["dolby_vision_auto"]["label"],
                    COLOR_PRESET_LOOKUP["dolby_vision_pq"]["label"],
                    COLOR_PRESET_LOOKUP["dolby_vision_hlg"]["label"],
                ]
            self.color_preset_combo.config(values=values)
            current_key = self.color_preset_hdr_var.get()
            if current_key in ("dolby_vision_auto", "dolby_vision_pq",
                                "dolby_vision_hlg"):
                label = COLOR_PRESET_LOOKUP[current_key]["label"]
            else:
                label = values[0]
                self.color_preset_hdr_var.set("dolby_vision_auto")
            self.color_preset_combo.set(label)
            self._toggle_hdr_metadata_visibility()
            return
        if self.output_format_var.get() == "hdr":
            values = [COLOR_PRESET_LOOKUP[k]["label"] for k in ("bt2020_pq", "bt2020_hlg")]
            current_key = self.color_preset_hdr_var.get()
        else:
            values = [COLOR_PRESET_LOOKUP[k]["label"] for k in
                      ("bt709", "bt601_ntsc", "bt601_pal", "srgb", "bt2020_sdr")]
            current_key = self.color_preset_sdr_var.get()
        self.color_preset_combo.config(values=values)
        label = COLOR_PRESET_LOOKUP.get(current_key, {}).get("label", values[0])
        if label not in values:
            label = values[0]
        self.color_preset_combo.set(label)
        self._toggle_hdr_metadata_visibility()

    def _on_color_preset_selected(self, event=None):
        label = self.color_preset_combo.get()
        key = next((k for k, v in COLOR_PRESET_LOOKUP.items() if v["label"] == label), None)
        if key is None:
            return
        mode = COLOR_PRESET_LOOKUP[key]["mode"]
        if mode in ("hdr", "dv"):
            self.color_preset_hdr_var.set(key)
        else:
            self.color_preset_sdr_var.set(key)

    def _get_active_color_preset_key(self):
        if self.output_format_var.get() == "hdr":
            return self.color_preset_hdr_var.get()
        return self.color_preset_sdr_var.get()

    def _get_active_color_preset(self):
        return COLOR_PRESET_LOOKUP.get(self._get_active_color_preset_key(), COLOR_PRESET_LOOKUP["bt709"])

    def _toggle_hdr_metadata_visibility(self):
        if hasattr(self, "hdr_meta_frame"):
            if self.output_format_var.get() == "hdr":
                self.hdr_meta_frame.pack(fill=tk.X, pady=(3, 0))
            else:
                self.hdr_meta_frame.pack_forget()
        if hasattr(self, "hdr2sdr_frame"):
            if self.output_format_var.get() == "sdr":
                self.hdr2sdr_frame.pack(fill=tk.X, pady=(5, 0))
            else:
                self.hdr2sdr_frame.pack_forget()
        if hasattr(self, "dovi_frame"):
            if self.output_format_var.get() == "dolby_vision":
                self.dovi_frame.pack(fill=tk.X, pady=(5, 0))
            else:
                self.dovi_frame.pack_forget()
        if hasattr(self, "sdr2hdr_frame"):
            if self.output_format_var.get() in ("hdr", "dolby_vision"):
                self.sdr2hdr_frame.pack(fill=tk.X, pady=(5, 0))
                self._refresh_sdr_to_hdr_state()
            else:
                self.sdr2hdr_frame.pack_forget()

    def _populate_dovi_mastering_combo(self):
        if self._dovi_combo_populated:
            return
        entries = list_dolby_mastering_displays()
        if not entries:
            self.dovi_mastering_combo.config(values=["(cm_analyze not found)"])
            self.dovi_mastering_combo.set("(cm_analyze not found)")
            return
        labels = [f"{i}: {name}" for i, name in entries]
        self.dovi_mastering_combo.config(values=labels)
        default_id = self.dovi_mastering_id_var.get()
        chosen = labels[0]
        for label in labels:
            if label.startswith(f"{default_id}:"):
                chosen = label
                break
        self.dovi_mastering_combo.set(chosen)
        m = re.match(r'(\d+):', chosen)
        if m:
            self.dovi_mastering_id_var.set(m.group(1))
        self._dovi_combo_populated = True

    def _on_dovi_mastering_selected(self, event=None):
        label = self.dovi_mastering_combo.get()
        m = re.match(r'(\d+):', label)
        if m:
            self.dovi_mastering_id_var.set(m.group(1))

    def _on_sdr_to_hdr_toggle(self):
        self._refresh_sdr_to_hdr_state()
        self._update_selected_jobs("sdr_to_hdr")

    def _refresh_sdr_to_hdr_state(self):
        if not hasattr(self, "sdr_to_hdr_res_combo"):
            return
        on = self.sdr_to_hdr_var.get()
        backend = self.encoder_backend_var.get()
        family = self.encoder_family_var.get()
        fmt = self.output_format_var.get()
        backend_ok = (family == "nvenc" and backend in (
            "nvencc_with_ffmpeg", "nvencc_only",
            "nvencc_video_with_ffmpeg_audio"))
        fmt_ok = fmt in ("hdr", "dolby_vision")
        self.sdr_to_hdr_cb.config(state="normal" if (backend_ok and fmt_ok) else "disabled")
        if hasattr(self, "sdr_to_hdr_pipeline_combo"):
            self.sdr_to_hdr_pipeline_combo.config(state="readonly" if on else "disabled")
        self.sdr_to_hdr_res_combo.config(state="readonly" if on else "disabled")
        if hasattr(self, "sdr_to_hdr_all_intra_cb"):
            self.sdr_to_hdr_all_intra_cb.config(state="normal" if on else "disabled")
        entry_state = "normal" if on else "disabled"
        if hasattr(self, "sdr_to_hdr_contrast_entry"):
            self.sdr_to_hdr_contrast_entry.config(state=entry_state)
        if hasattr(self, "sdr_to_hdr_saturation_entry"):
            self.sdr_to_hdr_saturation_entry.config(state=entry_state)
        if hasattr(self, "sdr_to_hdr_middlegray_entry"):
            self.sdr_to_hdr_middlegray_entry.config(state=entry_state)

        warn_active = False
        if on and hasattr(self, "burn_subtitles_var") and self.burn_subtitles_var.get():
            pipe_mode = getattr(self, "truehdr_pipeline_var", tk.StringVar(value="auto")).get()
            if pipe_mode in ("auto", "1-pass"):
                warn_active = True

        if hasattr(self, "sdr_to_hdr_subtitle_warn_lbl"):
            if warn_active:
                self.sdr_to_hdr_subtitle_warn_lbl.pack(fill=tk.X, pady=(2, 0))
            else:
                self.sdr_to_hdr_subtitle_warn_lbl.pack_forget()

        # If HLG preset is selected, force PQ when SDR→HDR is on
        if on and fmt_ok:
            ck = self.color_preset_hdr_var.get()
            if ck in ("dolby_vision_hlg", "bt2020_hlg"):
                self.color_preset_hdr_var.set(
                    "dolby_vision_pq" if fmt == "dolby_vision" else "bt2020_pq")
                self._update_color_preset_options()

    def _on_delivery_target_changed(self):
        code = DELIVERY_TARGET_LOOKUP.get(self.audio_delivery_target_var.get(), "custom")
        hints = {
            "custom": "Manual track selection. Sofalizer requires a surround source.",
            "youtube_stereo":
                "Auto-adapts: mono→stereo dupe, stereo→re-encode, surround→Sofalizer binaural.",
            "youtube_stereo_51":
                "Surround sources get Sofalizer stereo + a separate 5.1 AAC bed. "
                "Stereo/mono sources degrade to a single stereo track.",
            "youtube_stereo_eclipsa":
                "Sofalizer stereo + IAMF/Eclipsa 5.1.2. Requires FFmpeg-only backend. "
                "NOTE: YouTube Studio upload of Eclipsa multi-stream is unreliable — "
                "use API uploads if surround tracks matter.",
            "archival":
                "Copies the source audio bitstream unchanged. Non-YouTube-compatible "
                "codecs will warn in the console.",
        }
        if hasattr(self, "delivery_hint_label"):
            self.delivery_hint_label.config(text=hints.get(code, ""))

        manual_state = "normal" if code == "custom" else "disabled"
        for cb in (getattr(self, "audio_cb_mono", None),
                   getattr(self, "audio_cb_stereo", None),
                   getattr(self, "audio_cb_sofa", None),
                   getattr(self, "audio_cb_surround", None),
                   getattr(self, "audio_cb_passthrough", None)):
            if cb:
                cb.config(state=manual_state)

        archival = (code == "archival")
        sofa_state = "disabled" if archival else "normal"
        if hasattr(self, "sofa_entry"):
            self.sofa_entry.config(state=sofa_state)
        if hasattr(self, "sofa_browse_btn"):
            self.sofa_browse_btn.config(state=sofa_state)
        for e in getattr(self, "sofa_spk_entries", {}).values():
            e.config(state=sofa_state)

    # ---------- UI Setup: Encoder ----------
    def setup_encoder_tab(self, parent):
        scroll_frame = parent
        family_group = ttk.LabelFrame(scroll_frame, text="Encoder Engine", padding=10)
        family_group.pack(fill=tk.X, pady=5, padx=5)
        ttk.Radiobutton(family_group, text="NVIDIA NVENC (Hardware)", variable=self.encoder_family_var,
                        value="nvenc").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(family_group, text="CPU Software (libx264 / libx265 / libsvtav1)",
                        variable=self.encoder_family_var,
                        value="cpu_software").pack(side=tk.LEFT, padx=15)
        self.cpu_settings_group = ttk.LabelFrame(scroll_frame, text="CPU Software Settings", padding=10)
        self.cpu_settings_group.pack(fill=tk.X, pady=5, padx=5)
        ttk.Label(self.cpu_settings_group, text="x264 Preset:").grid(row=0, column=0, sticky=tk.W, pady=2)
        x264_presets = ["ultrafast", "superfast", "veryfast", "faster", "fast",
                        "medium", "slow", "slower", "veryslow"]
        self.cpu_x264_combo = ttk.Combobox(self.cpu_settings_group, textvariable=self.cpu_x264_preset_var,
                                           values=x264_presets, width=12, state="readonly")
        self.cpu_x264_combo.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(self.cpu_settings_group, text="x265 Preset:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.cpu_x265_combo = ttk.Combobox(self.cpu_settings_group, textvariable=self.cpu_x265_preset_var,
                                           values=x264_presets, width=12, state="readonly")
        self.cpu_x265_combo.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(self.cpu_settings_group, text="SVT-AV1 Preset:").grid(row=2, column=0, sticky=tk.W, pady=2)
        svt_presets = [str(i) for i in range(0, 14)]
        self.cpu_svt_combo = ttk.Combobox(self.cpu_settings_group, textvariable=self.cpu_svtav1_preset_var,
                                          values=svt_presets, width=12, state="readonly")
        self.cpu_svt_combo.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(self.cpu_svt_combo, "SVT-AV1 preset (0-13). 4=Very slow, 6-7=Balanced high quality, 8-10=Fast.")
        ttk.Label(self.cpu_settings_group, text="CRF Override:").grid(row=3, column=0, sticky=tk.W, pady=2)
        self.cpu_crf_entry = ttk.Entry(self.cpu_settings_group, textvariable=self.cpu_crf_var, width=6)
        self.cpu_crf_entry.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(self.cpu_crf_entry,
                "Set to 0 to use Bitrate targeting. Set to 1-51 (e.g. 18-23) to use Constant Rate Factor instead.")
        basic_group = ttk.LabelFrame(scroll_frame, text="Basic NVENC Settings", padding=10)
        basic_group.pack(fill=tk.X, pady=5, padx=5)
        ttk.Label(basic_group, text="Backend:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.backend_combo = ttk.Combobox(
            basic_group, textvariable=self.encoder_backend_var,
            values=["ffmpeg_only", "nvencc_with_ffmpeg", "nvencc_only", "nvencc_video_with_ffmpeg_audio"],
            width=26, state="readonly")
        self.backend_combo.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(self.backend_combo,
                "ffmpeg_only = all FFmpeg. nvencc_with_ffmpeg = preprocess + NVEncC encode. "
                "nvencc_only = NVEncC only. nvencc_video_with_ffmpeg_audio = NVEncC video + FFmpeg audio.")
        ttk.Label(basic_group, text="Preset:").grid(row=1, column=0, sticky=tk.W, pady=2)
        preset_combo = ttk.Combobox(basic_group, textvariable=self.nvenc_preset_var,
                                    values=[f"p{i}" for i in range(1, 8)], width=10, state="readonly")
        preset_combo.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(preset_combo, "NVENC Preset. p1 is fastest, p7 is slowest/highest quality.")
        ttk.Label(basic_group, text="Tune:").grid(row=2, column=0, sticky=tk.W, pady=2)
        tune_combo = ttk.Combobox(basic_group, textvariable=self.nvenc_tune_var,
                                  values=["hq", "uhq", "ll", "ull", "lossless"], width=10, state="readonly")
        tune_combo.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(tune_combo, "NVENC Tuning. hq=High Quality, uhq=Ultra High Quality (HEVC/AV1 only; falls back to hq for H.264), ll=Low Latency, ull=Ultra Low Latency.")
        ttk.Label(basic_group, text="Codec:").grid(row=3, column=0, sticky=tk.W, pady=2)
        self.video_codec_combo = ttk.Combobox(basic_group, textvariable=self.video_codec_var,
                                              values=["h264", "hevc", "av1"], width=10, state="readonly")
        self.video_codec_combo.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(self.video_codec_combo, "Output codec. HDR requires HEVC or AV1.")
        ttk.Label(basic_group, text="Chroma Subsampling:").grid(row=4, column=0, sticky=tk.W, pady=2)
        self.chroma_combo = ttk.Combobox(basic_group, values=CHROMA_LABELS, width=10, state="readonly")
        self.chroma_combo.grid(row=4, column=1, sticky=tk.W, padx=5, pady=2)
        self.chroma_combo.bind("<<ComboboxSelected>>", self._on_chroma_selected)
        ToolTip(self.chroma_combo,
                "4:2:0 = All encoders (YouTube default).\n"
                "4:2:2 / 4:4:4 = CPU software only (libx264/libx265).\n"
                "NVENC, NVEncC and SVT-AV1 are locked to 4:2:0.")
        ttk.Label(basic_group, text="Profile (SDR):").grid(row=5, column=0, sticky=tk.W, pady=2)
        profile_sdr_combo = ttk.Combobox(basic_group, textvariable=self.nvenc_profile_sdr_var,
                                         values=["high", "main", "baseline"], width=10, state="readonly")
        profile_sdr_combo.grid(row=5, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(profile_sdr_combo, "NVENC Profile for SDR output (hardware only).")
        ttk.Label(basic_group, text="Profile (HDR):").grid(row=6, column=0, sticky=tk.W, pady=2)
        profile_hdr_combo = ttk.Combobox(basic_group, textvariable=self.nvenc_profile_hdr_var,
                                         values=["main10"], width=10, state="readonly")
        profile_hdr_combo.grid(row=6, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(profile_hdr_combo, "NVENC Profile for HDR output (must be main10).")
        ttk.Label(basic_group, text="Decode Mode:").grid(row=7, column=0, sticky=tk.W, pady=2)
        decode_mode_combo = ttk.Combobox(basic_group, textvariable=self.nvencc_decode_mode_var,
                                         values=["auto", "avhw", "avsw"], width=10, state="readonly")
        decode_mode_combo.grid(row=7, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(decode_mode_combo, "NVEncC input reader: auto / avhw / avsw.")
        ttk.Label(basic_group, text="FFmpeg Threads:").grid(row=8, column=0, sticky=tk.W, pady=2)
        ffmpeg_threads_entry = ttk.Entry(basic_group, textvariable=self.ffmpeg_threads_var, width=10)
        ffmpeg_threads_entry.grid(row=8, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(ffmpeg_threads_entry, "FFmpeg `-threads` value. Use 0 for auto, or a positive integer.")
        ttk.Label(basic_group, text="FFmpeg Priority:").grid(row=9, column=0, sticky=tk.W, pady=2)
        ffmpeg_priority_combo = ttk.Combobox(basic_group, textvariable=self.ffmpeg_priority_var,
                                             values=FFMPEG_PRIORITY_LABELS, width=14, state="readonly")
        ffmpeg_priority_combo.grid(row=9, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(ffmpeg_priority_combo,
                "FFmpeg process priority (Windows). Non-Windows systems ignore this setting.")
        gop_group = ttk.LabelFrame(scroll_frame, text="GOP & B-Frames", padding=10)
        gop_group.pack(fill=tk.X, pady=5, padx=5)
        ttk.Label(gop_group, text="B-Frames:").grid(row=0, column=0, sticky=tk.W, pady=2)
        bframes_entry = ttk.Entry(gop_group, textvariable=self.nvenc_bframes_var, width=5)
        bframes_entry.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(bframes_entry, "Number of B-Frames. Default is 4. YouTube recommends 2 for H.264.")
        ttk.Label(gop_group, text="B-Ref Mode:").grid(row=1, column=0, sticky=tk.W, pady=2)
        bref_combo = ttk.Combobox(gop_group, textvariable=self.nvenc_b_ref_mode_var,
                                  values=["disabled", "each", "middle"], width=10, state="readonly")
        bref_combo.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(bref_combo, "B-Frame reference mode. middle is standard.")
        self.inter_all_i_cb = ttk.Checkbutton(
            gop_group, text="All-Intra (All-I) for NVENC Prepasses / Intermediates",
            variable=self.nvenc_intermediate_all_i_var)
        self.inter_all_i_cb.grid(row=2, column=0, columnspan=2, sticky=tk.W, padx=5, pady=(4, 2))
        ToolTip(self.inter_all_i_cb,
                "Encode intermediate prepasses (TrueHDR and SuperRes) using All-Intra frames (GOP 1).\n"
                "Eliminates temporal compression artifacts and provides instant downstream seeking,\n"
                "at the cost of larger temporary intermediate files. Default: ON.")
        rc_group = ttk.LabelFrame(scroll_frame, text="Rate Control & Quality", padding=10)
        rc_group.pack(fill=tk.X, pady=5, padx=5)
        ttk.Label(rc_group, text="RC Lookahead:").grid(row=0, column=0, sticky=tk.W, pady=2)
        lookahead_entry = ttk.Entry(rc_group, textvariable=self.nvenc_rc_lookahead_var, width=5)
        lookahead_entry.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(rc_group, text="Multipass:").grid(row=1, column=0, sticky=tk.W, pady=2)
        multipass_combo = ttk.Combobox(rc_group, textvariable=self.nvenc_multipass_var,
                                       values=["disabled", "qres", "fullres"], width=10, state="readonly")
        multipass_combo.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(rc_group, text="Spatial AQ:").grid(row=2, column=0, sticky=tk.W, pady=2)
        spatial_combo = ttk.Combobox(rc_group, textvariable=self.nvenc_spatial_aq_var,
                                     values=["0", "1"], width=5, state="readonly")
        spatial_combo.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(rc_group, text="Temporal AQ:").grid(row=3, column=0, sticky=tk.W, pady=2)
        temporal_combo = ttk.Combobox(rc_group, textvariable=self.nvenc_temporal_aq_var,
                                      values=["0", "1"], width=5, state="readonly")
        temporal_combo.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        color_group = ttk.LabelFrame(scroll_frame, text="NVEncC Color (Details)", padding=10)
        color_group.pack(fill=tk.X, pady=5, padx=5)
        ttk.Label(color_group, text="Color Tags:").grid(row=0, column=0, sticky=tk.W, pady=2)
        color_mode_combo = ttk.Combobox(color_group, textvariable=self.nvencc_color_tag_mode_var,
                                        values=["auto", "custom"], width=10, state="readonly")
        color_mode_combo.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        ToolTip(color_mode_combo, "auto = use the Color Preset from the Video tab. custom = use values below.")
        ttk.Label(color_group, text="Output Depth:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.nvencc_output_depth_combo = ttk.Combobox(color_group, textvariable=self.nvencc_output_depth_var,
                                                      values=["auto", "8", "10"], width=10, state="readonly")
        self.nvencc_output_depth_combo.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(color_group, text="Primaries:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.nvencc_color_prim_combo = ttk.Combobox(color_group, textvariable=self.nvencc_color_prim_var,
                                                    values=["bt709", "bt2020"], width=12, state="readonly")
        self.nvencc_color_prim_combo.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(color_group, text="Transfer:").grid(row=3, column=0, sticky=tk.W, pady=2)
        self.nvencc_color_transfer_combo = ttk.Combobox(color_group, textvariable=self.nvencc_color_transfer_var,
                                                        values=["bt709", "smpte2084", "arib-std-b67"],
                                                        width=12, state="readonly")
        self.nvencc_color_transfer_combo.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(color_group, text="Matrix:").grid(row=4, column=0, sticky=tk.W, pady=2)
        self.nvencc_color_matrix_combo = ttk.Combobox(color_group, textvariable=self.nvencc_color_matrix_var,
                                                      values=["bt709", "bt2020nc"], width=12, state="readonly")
        self.nvencc_color_matrix_combo.grid(row=4, column=1, sticky=tk.W, padx=5, pady=2)
        strict_color_tag_cb = ttk.Checkbutton(color_group, text="Strict: no extra color tagging",
                                              variable=self.nvencc_strict_no_color_tagging_var,
                                              command=lambda: self._update_selected_jobs(
                                                  'nvencc_strict_no_color_tagging'))
        strict_color_tag_cb.grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=2)
        self._toggle_nvencc_color_mode_controls()
        self._toggle_encoder_family_ui()
        self._update_chroma_options()

    def setup_output_tab(self, parent):
        dest_group = ttk.LabelFrame(parent, text="Destination Location", padding=10)
        dest_group.pack(fill=tk.X, pady=(0, 5))
        loc_row = ttk.Frame(dest_group)
        loc_row.pack(fill=tk.X)
        ttk.Label(loc_row, text="Location:").pack(side=tk.LEFT, padx=(0, 10))
        rb_local = ttk.Radiobutton(loc_row, text="Local", variable=self.output_mode_var,
                                   value="local", command=lambda: self._update_selected_jobs("output_mode"))
        rb_local.pack(side=tk.LEFT)
        ToolTip(rb_local, "Output saved next to the original input video.")
        rb_pooled = ttk.Radiobutton(loc_row, text="Pooled", variable=self.output_mode_var,
                                    value="pooled", command=lambda: self._update_selected_jobs("output_mode"))
        rb_pooled.pack(side=tk.LEFT, padx=(15, 0))
        ToolTip(rb_pooled, "Output saved in the script's working directory (pooled).")
        subfolder_group = ttk.LabelFrame(parent, text="Directory Structure & Subfolders", padding=10)
        subfolder_group.pack(fill=tk.X, pady=5)
        sf_row1 = ttk.Frame(subfolder_group)
        sf_row1.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(sf_row1, text="Primary Folder:").pack(side=tk.LEFT, padx=(0, 5))
        self.subfolder_mode_combo = ttk.Combobox(sf_row1, textvariable=self.subfolder_mode_var,
                                                 values=SUBFOLDER_MODE_LABELS, state="readonly", width=38)
        self.subfolder_mode_combo.pack(side=tk.LEFT, padx=(0, 15))
        self.subfolder_mode_combo.bind("<<ComboboxSelected>>", self._on_subfolder_mode_selected)
        cb_sub_subs = ttk.Checkbutton(sf_row1, text="Include Subtitle Folder",
                                      variable=self.output_subfolder_by_subtitle_var,
                                      command=lambda: self._update_selected_jobs("output_subfolder_by_subtitle"))
        cb_sub_subs.pack(side=tk.LEFT, padx=(0, 15))
        self.cb_group_video = ttk.Checkbutton(sf_row1, text="Also Group by Video",
                                              variable=self.group_by_video_var,
                                              command=lambda: self._update_selected_jobs("group_by_video"))
        self.cb_group_video.pack(side=tk.LEFT, padx=(0, 15))
        self.cb_group_preset = ttk.Checkbutton(sf_row1, text="Also Group by Preset",
                                               variable=self.group_by_preset_var,
                                               command=lambda: self._update_selected_jobs("group_by_preset"))
        self.cb_group_preset.pack(side=tk.LEFT)
        sf_row1b = ttk.Frame(subfolder_group)
        sf_row1b.pack(fill=tk.X, pady=(2, 2))
        self.cb_group_dr = ttk.Checkbutton(sf_row1b, text="Also Group by DR (HDR/SDR)",
                                           variable=self.group_by_dr_var,
                                           command=lambda: self._update_selected_jobs("group_by_dr"))
        self.cb_group_dr.pack(side=tk.LEFT, padx=(0, 15))
        self.cb_group_language = ttk.Checkbutton(sf_row1b, text="Also Group by Language",
                                                 variable=self.group_by_language_var,
                                                 command=lambda: self._update_selected_jobs("group_by_language"))
        self.cb_group_language.pack(side=tk.LEFT)
        sf_row2 = ttk.Frame(subfolder_group)
        sf_row2.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(sf_row2, text="Subfolder Override:").pack(side=tk.LEFT, padx=(0, 5))
        override_entry = ttk.Entry(sf_row2, textvariable=self.subfolder_override_var, width=28)
        override_entry.pack(side=tk.LEFT)
        ttk.Label(sf_row2, text="Suffix Override:").pack(side=tk.LEFT, padx=(15, 2))
        suffix_entry = ttk.Entry(sf_row2, textvariable=self.output_suffix_override_var, width=16)
        suffix_entry.pack(side=tk.LEFT, padx=2)
        split_group = ttk.LabelFrame(parent, text="Chapter Splitting & Segment Export", padding=10)
        split_group.pack(fill=tk.X, pady=5)
        cb_chapters = ttk.Checkbutton(split_group, text="Render by Chapters (Split by metadata markers)",
                                      variable=self.render_by_chapters_var,
                                      command=lambda: [self._update_audio_options_ui(),
                                                       self._update_selected_jobs('render_by_chapters')])
        cb_chapters.pack(anchor="w", pady=(0, 2))
        cb_split_subs = ttk.Checkbutton(split_group, text="Export Subtitle chunks per split",
                                        variable=self.split_subtitles_by_chapter_var,
                                        command=lambda: self._update_selected_jobs('split_subtitles_by_chapter'))
        cb_split_subs.pack(anchor="w", padx=20, pady=(2, 0))
        cb_split_json = ttk.Checkbutton(split_group, text="Export Metadata JSON chunks per split",
                                        variable=self.split_json_by_chapter_var,
                                        command=lambda: self._update_selected_jobs('split_json_by_chapter'))
        cb_split_json.pack(anchor="w", padx=20, pady=(2, 2))
        json_meta_row = ttk.Frame(split_group)
        json_meta_row.pack(fill=tk.X, padx=20, pady=(2, 0))
        ttk.Label(json_meta_row, text="JSON Suffix:").pack(side=tk.LEFT, padx=(0, 4))
        ch_sfx_entry = ttk.Entry(json_meta_row, textvariable=self.chapter_json_suffix_var, width=10)
        ch_sfx_entry.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(ch_sfx_entry, "Auto-detect chapter metadata JSON named <video><suffix>.json (default: -shorts)")
        ttk.Label(json_meta_row, text="Metadata JSON:").pack(side=tk.LEFT, padx=(0, 4))
        ch_json_entry = ttk.Entry(json_meta_row, textvariable=self.chapter_metadata_json_path_var)
        ch_json_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ToolTip(ch_json_entry, "Optional explicit JSON file overriding auto-detected <video>-shorts.json")
        ttk.Button(json_meta_row, text="Browse...", width=9,
                   command=self._browse_chapter_metadata_json).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(json_meta_row, text="Clear", width=6,
                   command=lambda: self.chapter_metadata_json_path_var.set("")).pack(side=tk.LEFT, padx=(4, 0))
        test_ch_row = ttk.Frame(split_group)
        test_ch_row.pack(fill=tk.X, padx=20, pady=(4, 0))
        cb_test_ch = ttk.Checkbutton(
            test_ch_row,
            text="Test Render: All / Specific Chapters (unchecked = Chapter 1 only):",
            variable=self.test_all_chapters_var,
        )
        cb_test_ch.pack(side=tk.LEFT, padx=(0, 6))
        ToolTip(
            cb_test_ch,
            "Unchecked (default): Test Render (5s) only tests Chapter 1.\n"
            "Checked: tests ALL chapters (if box is blank) or specific 1-based chapters (e.g. 2, 1,3,5, or 2-4).",
        )
        test_ch_entry = ttk.Entry(test_ch_row, textvariable=self.test_chapters_spec_var, width=14)
        test_ch_entry.pack(side=tk.LEFT)
        test_ch_entry.bind("<KeyRelease>", lambda _e: self._on_test_chapters_spec_edit())
        ToolTip(test_ch_entry, "Leave blank for ALL chapters, or enter 1-based chapters/ranges (e.g. 2 or 1,3,5 or 2-4)")
        ttk.Label(test_ch_row, text="(blank = all, or e.g. 2, 1,3, 2-4)").pack(side=tk.LEFT, padx=(6, 0))

    def _on_test_chapters_spec_edit(self):
        if (self.test_chapters_spec_var.get() or "").strip():
            self.test_all_chapters_var.set(True)

    def _browse_chapter_metadata_json(self):
        path = filedialog.askopenfilename(
            title="Select Chapter Metadata JSON",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            self.chapter_metadata_json_path_var.set(path)

    def _on_subfolder_mode_selected(self, event=None):
        self._update_subfolder_modifier_states()
        self._update_selected_jobs("subfolder_mode", "output_to_subfolders", "group_by_resolution")

    def _update_subfolder_modifier_states(self):
        disp = self.subfolder_mode_var.get()
        mode = SUBFOLDER_MODE_VALUE_MAP.get(disp, "none")
        if hasattr(self, 'cb_group_video'):
            self.cb_group_video.config(state="disabled" if mode == "video" else "normal")
        if hasattr(self, 'cb_group_preset'):
            self.cb_group_preset.config(state="disabled" if mode == "preset" else "normal")

    def _filter_preset_names(self, query):
        """Return preset names matching all whitespace-separated query tokens (case-insensitive)."""
        all_names = self.preset_manager.get_preset_names() if hasattr(self, 'preset_manager') else []
        terms = (query or "").strip().lower().split()
        if not terms:
            return all_names
        return [n for n in all_names if all(t in n.lower() for t in terms)]

    def _adjust_preset_combo_width(self):
        if not hasattr(self, 'preset_combo') or not self.preset_combo:
            return
        search_active = bool(hasattr(self, 'preset_search_var') and self.preset_search_var.get().strip())
        all_names = self.preset_manager.get_preset_names() if hasattr(self, 'preset_manager') else []
        current_values = list(self.preset_combo['values'] or [])
        if not current_values and all_names and not search_active:
            self.preset_combo['values'] = all_names
        names = all_names or current_values
        if not names:
            self.preset_combo.config(width=24)
            return
        max_len = max(len(str(n)) for n in names)
        try:
            combo_font = self.preset_combo.cget("font")
            f = font.Font(font=combo_font) if combo_font else font.nametofont("TkDefaultFont")
            max_px = max(f.measure(str(n)) for n in names)
            char_w = f.measure('0') or 7
            font_based_width = int(math.ceil(max_px / char_w)) + 3
        except Exception:
            font_based_width = max_len + 3
        new_width = max(font_based_width, max_len + 2, 24)
        if self.preset_combo.cget('width') != new_width:
            self.preset_combo.config(width=new_width)

    def _update_preset_search_count(self, filtered_count, total_count):
        if not hasattr(self, 'preset_search_count_label'):
            return
        query = self.preset_search_var.get().strip() if hasattr(self, 'preset_search_var') else ""
        if query:
            self.preset_search_count_label.config(text=f"({filtered_count}/{total_count})")
        else:
            self.preset_search_count_label.config(text="")

    def _update_preset_combo_list(self):
        if hasattr(self, 'preset_manager') and hasattr(self, 'preset_combo'):
            all_names = self.preset_manager.get_preset_names()
            query = self.preset_search_var.get() if hasattr(self, 'preset_search_var') else ""
            filtered = self._filter_preset_names(query)
            self.preset_combo['values'] = filtered
            self._update_preset_search_count(len(filtered), len(all_names))
            self._adjust_preset_combo_width()

    def _close_preset_search_popup(self):
        if getattr(self, '_preset_search_popup', None) is not None:
            try:
                self._preset_search_popup.destroy()
            except tk.TclError:
                pass
            self._preset_search_popup = None
            self._preset_search_listbox = None
            self._preset_search_has_matches = False

    def _check_close_preset_search_popup(self):
        if getattr(self, '_preset_search_popup', None) is None:
            return
        try:
            focused = self.root.focus_get()
        except tk.TclError:
            focused = None
        if focused in (getattr(self, 'preset_search_entry', None), self._preset_search_listbox):
            return
        self._close_preset_search_popup()

    def _show_preset_search_popup(self, matches):
        if not hasattr(self, 'preset_search_entry') or not self.preset_search_entry.winfo_ismapped():
            return
        try:
            x = self.preset_search_entry.winfo_rootx()
            y = self.preset_search_entry.winfo_rooty() + self.preset_search_entry.winfo_height() + 2
            entry_w = max(self.preset_search_entry.winfo_width(), 280)
        except tk.TclError:
            return

        if self._preset_search_popup is None or not self._preset_search_popup.winfo_exists():
            popup = tk.Toplevel(self.preset_search_entry)
            popup.wm_overrideredirect(True)
            frame = ttk.Frame(popup, relief=tk.SOLID, borderwidth=1)
            frame.pack(fill=tk.BOTH, expand=True)
            scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            lb = tk.Listbox(frame, exportselection=False, activestyle="dotbox",
                            yscrollcommand=scrollbar.set)
            lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.config(command=lb.yview)
            lb.bind("<ButtonRelease-1>", self._on_preset_search_listbox_click)
            lb.bind("<Return>", self._on_preset_search_enter)
            lb.bind("<Escape>", self._on_preset_search_escape)
            self._preset_search_popup = popup
            self._preset_search_listbox = lb

        lb = self._preset_search_listbox
        lb.delete(0, tk.END)
        self._preset_search_has_matches = bool(matches)
        if matches:
            for name in matches:
                lb.insert(tk.END, name)
            lb.config(fg="black")
            curr = self.current_preset_var.get()
            sel_idx = matches.index(curr) if curr in matches else 0
            lb.selection_clear(0, tk.END)
            lb.selection_set(sel_idx)
            lb.activate(sel_idx)
            lb.see(sel_idx)
            rows = min(len(matches), 10)
        else:
            lb.insert(tk.END, "(No matching presets)")
            lb.config(fg="gray")
            rows = 1

        max_chars = max((len(m) for m in matches), default=24)
        popup_w = max(entry_w, min(max_chars * 8 + 28, 560))
        popup_h = rows * 20 + 6
        lb.config(height=rows)
        self._preset_search_popup.wm_geometry(f"{popup_w}x{popup_h}+{x}+{y}")

    def _on_preset_search_changed(self):
        if not hasattr(self, 'preset_manager') or not hasattr(self, 'preset_combo'):
            return
        query = self.preset_search_var.get()
        all_names = self.preset_manager.get_preset_names()
        filtered = self._filter_preset_names(query)
        self.preset_combo['values'] = filtered
        self._update_preset_search_count(len(filtered), len(all_names))

        if query.strip():
            try:
                focused = self.root.focus_get()
            except tk.TclError:
                focused = None
            if focused == getattr(self, 'preset_search_entry', None):
                self._show_preset_search_popup(filtered)
        else:
            self._close_preset_search_popup()

    def _select_preset_from_search(self, preset_name):
        if not preset_name or preset_name not in self.preset_manager.get_preset_names():
            return
        self._close_preset_search_popup()
        self.current_preset_var.set(preset_name)
        self.load_preset_to_gui(preset_name)

    def _on_preset_search_listbox_click(self, event=None):
        if not self._preset_search_has_matches or self._preset_search_listbox is None:
            return
        idx = self._preset_search_listbox.nearest(event.y) if event else None
        if idx is None or idx < 0:
            sel = self._preset_search_listbox.curselection()
            idx = sel[0] if sel else None
        if idx is not None and 0 <= idx < self._preset_search_listbox.size():
            self._select_preset_from_search(self._preset_search_listbox.get(idx))

    def _on_preset_search_nav(self, delta):
        filtered = self._filter_preset_names(self.preset_search_var.get())
        if self._preset_search_popup is None or not self._preset_search_popup.winfo_exists():
            self._show_preset_search_popup(filtered)
            return "break"
        if not self._preset_search_has_matches or self._preset_search_listbox is None:
            return "break"
        lb = self._preset_search_listbox
        size = lb.size()
        if size == 0:
            return "break"
        sel = lb.curselection()
        curr_idx = sel[0] if sel else -1
        next_idx = max(0, min(size - 1, curr_idx + delta))
        lb.selection_clear(0, tk.END)
        lb.selection_set(next_idx)
        lb.activate(next_idx)
        lb.see(next_idx)
        return "break"

    def _on_preset_search_enter(self, event=None):
        if (self._preset_search_popup is not None and self._preset_search_popup.winfo_exists()
                and self._preset_search_has_matches and self._preset_search_listbox is not None):
            sel = self._preset_search_listbox.curselection()
            idx = sel[0] if sel else 0
            if 0 <= idx < self._preset_search_listbox.size():
                self._select_preset_from_search(self._preset_search_listbox.get(idx))
                return "break"
        filtered = self._filter_preset_names(self.preset_search_var.get())
        if filtered and self.preset_search_var.get().strip():
            self._select_preset_from_search(filtered[0])
        return "break"

    def _on_preset_search_escape(self, event=None):
        if self._preset_search_popup is not None and self._preset_search_popup.winfo_exists():
            self._close_preset_search_popup()
        elif self.preset_search_var.get():
            self.preset_search_var.set("")
        return "break"

    def _clear_preset_search(self):
        self.preset_search_var.set("")
        self._close_preset_search_popup()
        if hasattr(self, 'preset_search_entry'):
            self.preset_search_entry.focus_set()

    def setup_presets_ui(self, parent):
        preset_pane = CollapsiblePane(parent, text="Workflow Presets", initial_state='expanded')
        preset_pane.pack(fill=tk.X, side=tk.TOP, pady=(0, 2))
        preset_container = preset_pane.container
        row_search = ttk.Frame(preset_container)
        row_search.pack(fill=tk.X, pady=(0, 3))
        ttk.Label(row_search, text="Search Preset:").pack(side=tk.LEFT, padx=(0, 5))
        self.preset_search_entry = ttk.Entry(row_search, textvariable=self.preset_search_var, width=30)
        self.preset_search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self.preset_search_entry.bind("<Down>", lambda e: self._on_preset_search_nav(1))
        self.preset_search_entry.bind("<Up>", lambda e: self._on_preset_search_nav(-1))
        self.preset_search_entry.bind("<Return>", self._on_preset_search_enter)
        self.preset_search_entry.bind("<KP_Enter>", self._on_preset_search_enter)
        self.preset_search_entry.bind("<Escape>", self._on_preset_search_escape)
        self.preset_search_entry.bind("<FocusOut>",
                                      lambda e: self.root.after(150, self._check_close_preset_search_popup))
        ToolTip(self.preset_search_entry,
                "Type to filter presets dynamically (space-separated words match anywhere in name).\n"
                "Use Up/Down + Enter or click a result to load it.")
        ttk.Button(row_search, text="✕", width=3, command=self._clear_preset_search).pack(side=tk.LEFT, padx=(0, 4))
        self.preset_search_count_label = ttk.Label(row_search, text="", foreground="gray")
        self.preset_search_count_label.pack(side=tk.LEFT)
        row1a = ttk.Frame(preset_container)
        row1a.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(row1a, text="Active Preset:").pack(side=tk.LEFT, padx=(0, 5))
        self.preset_combo = ttk.Combobox(row1a, textvariable=self.current_preset_var,
                                         values=self.preset_manager.get_preset_names(),
                                         state="readonly", postcommand=self._adjust_preset_combo_width)
        self.preset_combo.pack(side=tk.LEFT, padx=(0, 5))
        self.preset_combo.bind("<<ComboboxSelected>>",
                               lambda e: self.load_preset_to_gui(self.current_preset_var.get()))
        self._adjust_preset_combo_width()
        ttk.Button(row1a, text="New Preset", command=self.create_new_preset).pack(side=tk.LEFT, padx=2)
        ttk.Button(row1a, text="Save Changes", command=self.save_current_preset).pack(side=tk.LEFT, padx=2)
        row1b = ttk.Frame(preset_container)
        row1b.pack(fill=tk.X, pady=(2, 4))
        ttk.Button(row1b, text="Save As New...", command=self.save_preset_as_new).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(row1b, text="Rename", command=self.rename_current_preset).pack(side=tk.LEFT, padx=2)
        ttk.Button(row1b, text="Delete", command=self.delete_current_preset).pack(side=tk.LEFT, padx=2)
        row2 = ttk.LabelFrame(preset_container, text="Auto-Add Triggers (Add to Job Queue)", padding=5)
        row2.pack(fill=tk.X, pady=2)
        row2_1 = ttk.Frame(row2)
        row2_1.pack(fill=tk.X, pady=2)
        ttk.Label(row2_1, text="Trigger on Video:").pack(side=tk.LEFT, padx=(0, 5))
        cb_always = ttk.Checkbutton(row2_1, text="Always (Clean/Backup)",
                                    variable=self.trigger_video_always_var)
        cb_always.pack(side=tk.LEFT, padx=5)
        cb_fallback = ttk.Checkbutton(row2_1, text="Fallback (If No Subs)",
                                      variable=self.trigger_video_fallback_var)
        cb_fallback.pack(side=tk.LEFT, padx=5)
        row2_1b = ttk.Frame(row2)
        row2_1b.pack(fill=tk.X, pady=2)
        ttk.Label(row2_1b, text="Source color filter:").pack(side=tk.LEFT, padx=(0, 5))
        self.trigger_source_hdr_filter_combo = ttk.Combobox(
            row2_1b, textvariable=self.trigger_source_hdr_filter_var,
            values=TRIGGER_SOURCE_HDR_FILTERS, state="readonly", width=22)
        self.trigger_source_hdr_filter_combo.pack(side=tk.LEFT, padx=5)
        ToolTip(self.trigger_source_hdr_filter_combo,
                "Restrict auto-add to sources matching this color range. "
                "Any Source = no filter (default). "
                "SDR Only fires only when the source is SDR. "
                "HDR Only fires only when the source is HDR (PQ or HLG).")
        self.trigger_require_chapters_cb = ttk.Checkbutton(
            row2_1b, text="Require Chapters",
            variable=self.trigger_require_chapters_var)
        self.trigger_require_chapters_cb.pack(side=tk.LEFT, padx=(12, 0))
        ToolTip(self.trigger_require_chapters_cb,
                "Gate condition: only allow this preset's auto-add triggers to fire when "
                "the source video contains chapter markers.\n"
                "If checked and the video has no chapters, the preset is skipped even if "
                "Video or Subtitle triggers match.")
        row2_1d = ttk.Frame(row2)
        row2_1d.pack(fill=tk.X, pady=2)
        ttk.Label(row2_1d, text="Source/Top Orient:").pack(side=tk.LEFT, padx=(0, 4))
        self.trigger_source_orient_combo = ttk.Combobox(
            row2_1d, textvariable=self.trigger_source_orient_filter_var,
            values=TRIGGER_SOURCE_ORIENT_FILTERS, state="readonly", width=17)
        self.trigger_source_orient_combo.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(self.trigger_source_orient_combo,
                "Restrict auto-add by input video orientation (or Top/Left video for Hybrid Duo).\n"
                "Any = no filter (default), Horizontal (W > H), Vertical (W < H), Square (W = H).")
        ttk.Label(row2_1d, text="Duo Bot/Right Orient:").pack(side=tk.LEFT, padx=(0, 4))
        self.trigger_duo_bot_orient_combo = ttk.Combobox(
            row2_1d, textvariable=self.trigger_duo_bot_orient_filter_var,
            values=TRIGGER_DUO_BOT_ORIENT_FILTERS, state="readonly", width=19)
        self.trigger_duo_bot_orient_combo.pack(side=tk.LEFT, padx=(0, 4))
        ToolTip(self.trigger_duo_bot_orient_combo,
                "For Hybrid Duo presets: restrict auto-add by the paired Bottom/Right video's orientation.\n"
                "Supports Horizontal, Vertical, Square, Same as Top, or Different from Top.")
        row2_1c = ttk.Frame(row2)
        row2_1c.pack(fill=tk.X, pady=2)
        cb_video_exclude = ttk.Checkbutton(row2_1c, text="Exclude Video Suffix:",
                                           variable=self.trigger_video_exclude_enable_var)
        cb_video_exclude.pack(side=tk.LEFT, padx=(0, 2))
        entry_video_exclude_widget = ttk.Entry(row2_1c, textvariable=self.trigger_video_exclude_var, width=18)
        entry_video_exclude_widget.pack(side=tk.LEFT, padx=2)
        ToolTip(entry_video_exclude_widget,
                "Comma-separated video filename suffixes to skip for this preset (e.g. -top, -bot, _Replay).\n"
                "Applies only to the video filename, independent of subtitle suffix filters.")
        ttk.Label(row2_1c, text="Duo Top/Left:").pack(side=tk.LEFT, padx=(10, 2))
        entry_duo_top = ttk.Entry(row2_1c, textvariable=self.trigger_duo_top_suffix_var, width=14)
        entry_duo_top.pack(side=tk.LEFT, padx=2)
        ttk.Label(row2_1c, text="Bot/Right:").pack(side=tk.LEFT, padx=(6, 2))
        entry_duo_bot = ttk.Entry(row2_1c, textvariable=self.trigger_duo_bot_suffix_var, width=14)
        entry_duo_bot.pack(side=tk.LEFT, padx=2)
        ToolTip(entry_duo_top,
                "Comma-separated Top/Left video suffixes for Hybrid Duo pairing (paired by position with Bot/Right).\n"
                "Leave blank for defaults: -top, _top, -left, _left")
        ToolTip(entry_duo_bot,
                "Comma-separated Bot/Right video suffixes for Hybrid Duo pairing (paired by position with Top/Left).\n"
                "Leave blank for defaults: -bot, _bot, -right, _right")
        row2_2a = ttk.Frame(row2)
        row2_2a.pack(fill=tk.X, pady=2)
        ttk.Checkbutton(row2_2a, text="Trigger on Subtitle",
                        variable=self.trigger_scan_subs_var).pack(side=tk.LEFT, padx=(0, 5))
        cb_autodetect = ttk.Checkbutton(row2_2a, text="Auto-detect Subtitles",
                                        variable=self.trigger_autodetect_subs_var)
        cb_autodetect.pack(side=tk.LEFT, padx=(10, 5))
        row2_2b = ttk.Frame(row2)
        row2_2b.pack(fill=tk.X, pady=2)
        cb_restrict = ttk.Checkbutton(row2_2b, text="Restrict to Suffix:",
                                      variable=self.trigger_suffix_enable_var)
        cb_restrict.pack(side=tk.LEFT, padx=(0, 2))
        cb_include = ttk.Checkbutton(row2_2b, text="Include Suffix:",
                                     variable=self.trigger_include_suffix_var)
        cb_include.pack(side=tk.LEFT, padx=(5, 2))
        entry_widget = ttk.Entry(row2_2b, textvariable=self.trigger_suffix_var, width=8)
        entry_widget.pack(side=tk.LEFT, padx=2)
        cb_exclude = ttk.Checkbutton(row2_2b, text="Exclude Suffix:",
                                     variable=self.trigger_exclude_suffix_enable_var)
        cb_exclude.pack(side=tk.LEFT, padx=(10, 2))
        entry_exclude_widget = ttk.Entry(row2_2b, textvariable=self.trigger_exclude_suffix_var, width=12)
        entry_exclude_widget.pack(side=tk.LEFT, padx=2)

        def update_trigger_ui(*args):
            scan_on = self.trigger_scan_subs_var.get()
            autodetect_on = self.trigger_autodetect_subs_var.get()
            suffix_restrict = self.trigger_suffix_enable_var.get()
            suffix_include = self.trigger_include_suffix_var.get()
            suffix_exclude = self.trigger_exclude_suffix_enable_var.get()
            video_exclude = self.trigger_video_exclude_enable_var.get()
            entry_state = "normal" if (scan_on and (suffix_restrict or suffix_include)) else "disabled"
            entry_widget.config(state=entry_state)
            exclude_state = "normal" if ((scan_on or autodetect_on) and suffix_exclude) else (
                "normal" if suffix_exclude else "disabled")
            entry_exclude_widget.config(state=exclude_state)
            entry_video_exclude_widget.config(state="normal" if video_exclude else "disabled")

        def on_restrict_toggle(*args):
            if self.trigger_suffix_enable_var.get():
                self.trigger_include_suffix_var.set(False)
            update_trigger_ui()

        def on_include_toggle(*args):
            if self.trigger_include_suffix_var.get():
                self.trigger_suffix_enable_var.set(False)
            update_trigger_ui()

        self.trigger_scan_subs_var.trace_add("write", lambda *a: update_trigger_ui())
        self.trigger_autodetect_subs_var.trace_add("write", lambda *a: update_trigger_ui())
        self.trigger_suffix_enable_var.trace_add("write", on_restrict_toggle)
        self.trigger_include_suffix_var.trace_add("write", on_include_toggle)
        self.trigger_exclude_suffix_enable_var.trace_add("write", lambda *a: update_trigger_ui())
        self.trigger_video_exclude_enable_var.trace_add("write", lambda *a: update_trigger_ui())
        update_trigger_ui()

    def setup_input_pane(self, parent):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        file_group = ttk.LabelFrame(parent, text="Queues", padding=5)
        file_group.grid(row=0, column=0, sticky="nsew")
        file_group.rowconfigure(0, weight=1)
        file_group.columnconfigure(0, weight=1)
        paned = ttk.PanedWindow(file_group, orient=tk.VERTICAL)
        paned.grid(row=0, column=0, sticky="nsew")
        input_frame = ttk.LabelFrame(paned, text="Step 1: Input Files (Staging)", padding=5)
        paned.add(input_frame, weight=1)
        input_frame.rowconfigure(0, weight=1)
        input_frame.columnconfigure(0, weight=1)
        il_container = ttk.Frame(input_frame)
        il_container.grid(row=0, column=0, sticky="nsew")
        il_container.rowconfigure(0, weight=1)
        il_container.columnconfigure(0, weight=1)
        self.input_scrollbar_v = ttk.Scrollbar(il_container, orient=tk.VERTICAL)
        self.input_scrollbar_v.grid(row=0, column=1, sticky="ns")
        self.input_scrollbar_h = ttk.Scrollbar(il_container, orient=tk.HORIZONTAL)
        self.input_scrollbar_h.grid(row=1, column=0, sticky="ew")
        self.input_listbox = tk.Listbox(il_container, selectmode=tk.EXTENDED, exportselection=False,
                                        yscrollcommand=self.input_scrollbar_v.set,
                                        xscrollcommand=self.input_scrollbar_h.set)
        self.input_listbox.grid(row=0, column=0, sticky="nsew")
        self.input_scrollbar_v.config(command=self.input_listbox.yview)
        self.input_scrollbar_h.config(command=self.input_listbox.xview)
        self.input_listbox.bind("<Button-1>",
                                lambda e: self._handle_listbox_empty_click(e, self.input_listbox))
        input_toolbar = ttk.Frame(input_frame)
        input_toolbar.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        tb_row1 = ttk.Frame(input_toolbar)
        tb_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Button(tb_row1, text="Add to Jobs (Scan Triggers)",
                   command=self.promote_input_files_auto).pack(side=tk.LEFT, padx=2)
        ttk.Button(tb_row1, text="Add to Jobs (Force Current Preset)",
                   command=self.promote_input_files_manual).pack(side=tk.LEFT, padx=2)
        tb_row2 = ttk.Frame(input_toolbar)
        tb_row2.pack(fill=tk.X)
        ttk.Label(tb_row2, text="Filter:").pack(side=tk.LEFT, padx=(2, 2))
        self.input_filter_entry = ttk.Entry(tb_row2, textvariable=self.input_filter_var, width=12)
        self.input_filter_entry.pack(side=tk.LEFT, padx=2)
        ttk.Checkbutton(tb_row2, text="Inv",
                        variable=self.input_filter_inverse_var).pack(side=tk.LEFT, padx=2)
        ttk.Button(tb_row2, text="Clear Input", command=self.clear_input_queue).pack(side=tk.RIGHT, padx=2)
        ttk.Button(tb_row2, text="Remove Selected",
                   command=self.remove_from_input_queue).pack(side=tk.RIGHT, padx=2)
        job_frame = ttk.LabelFrame(paned, text="Step 2: Processing Jobs", padding=5)
        paned.add(job_frame, weight=1)
        job_frame.rowconfigure(0, weight=1)
        job_frame.columnconfigure(0, weight=1)
        jl_container = ttk.Frame(job_frame)
        jl_container.grid(row=0, column=0, sticky="nsew")
        jl_container.rowconfigure(0, weight=1)
        jl_container.columnconfigure(0, weight=1)
        self.job_scrollbar_v = ttk.Scrollbar(jl_container, orient=tk.VERTICAL)
        self.job_scrollbar_v.grid(row=0, column=1, sticky="ns")
        self.job_scrollbar_h = ttk.Scrollbar(jl_container, orient=tk.HORIZONTAL)
        self.job_scrollbar_h.grid(row=1, column=0, sticky="ew")
        self.job_listbox = tk.Listbox(jl_container, selectmode=tk.EXTENDED, exportselection=False,
                                      yscrollcommand=self.job_scrollbar_v.set,
                                      xscrollcommand=self.job_scrollbar_h.set)
        self.job_listbox.grid(row=0, column=0, sticky="nsew")
        self.job_scrollbar_v.config(command=self.job_listbox.yview)
        self.job_scrollbar_h.config(command=self.job_listbox.xview)
        self.job_listbox.bind("<<ListboxSelect>>", self.on_job_select)
        self.job_listbox.bind("<Button-1>",
                              lambda e: self._handle_listbox_empty_click(e, self.job_listbox))
        job_toolbar = ttk.Frame(job_frame)
        job_toolbar.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        jb_row1 = ttk.Frame(job_toolbar)
        jb_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Button(jb_row1, text="Select All", command=self.select_all_jobs).pack(side=tk.LEFT, padx=2)
        ttk.Button(jb_row1, text="Sel Preset",
                   command=self.select_jobs_by_current_preset).pack(side=tk.LEFT, padx=2)
        ttk.Button(jb_row1, text="Clear Jobs", command=self.clear_all_jobs).pack(side=tk.RIGHT, padx=2)
        ttk.Button(jb_row1, text="Remove Selected",
                   command=self.remove_selected_jobs).pack(side=tk.RIGHT, padx=2)
        jb_row2 = ttk.Frame(job_toolbar)
        jb_row2.pack(fill=tk.X)
        ttk.Label(jb_row2, text="Sort:").pack(side=tk.LEFT, padx=(2, 2))
        self.sort_name_button = ttk.Button(jb_row2, text="Name", width=8,
                                           command=lambda: self.sort_jobs("name"))
        self.sort_name_button.pack(side=tk.LEFT, padx=1)
        self.sort_preset_button = ttk.Button(jb_row2, text="Preset", width=8,
                                             command=lambda: self.sort_jobs("preset"))
        self.sort_preset_button.pack(side=tk.LEFT, padx=1)
        self.sort_sub_button = ttk.Button(jb_row2, text="Subtitle", width=9,
                                          command=lambda: self.sort_jobs("subtitle"))
        self.sort_sub_button.pack(side=tk.LEFT, padx=1)
        self.sort_lang_button = ttk.Button(jb_row2, text="Language", width=10,
                                           command=lambda: self.sort_jobs("language"))
        self.sort_lang_button.pack(side=tk.LEFT, padx=1)
        file_buttons_frame = ttk.Frame(file_group)
        file_buttons_frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        ttk.Button(file_buttons_frame, text="Add Files...", command=self.add_files).pack(side=tk.LEFT)
        ttk.Button(file_buttons_frame, text="Duplicate",
                   command=self.duplicate_selected_jobs).pack(side=tk.LEFT, padx=5)
        ttk.Button(file_buttons_frame, text="Remove Sel.",
                   command=self.remove_selected).pack(side=tk.LEFT)
        ttk.Button(file_buttons_frame, text="Clear All",
                   command=self.clear_all).pack(side=tk.LEFT, padx=5)

    def setup_video_tab(self, parent):
        geometry_group = ttk.LabelFrame(parent, text="Geometry & Layout", padding=10)
        geometry_group.pack(fill=tk.X, pady=(0, 5))
        orientation_frame = ttk.Frame(geometry_group)
        orientation_frame.pack(fill=tk.X)
        ttk.Label(orientation_frame, text="Orientation:").pack(side=tk.LEFT, padx=(0, 5))
        self.orientation_both_rb = ttk.Radiobutton(orientation_frame, text="Horizontal / Vertical",
                                                   variable=self.orientation_var,
                                                   value="horizontal + vertical",
                                                   command=self._toggle_orientation_options)
        self.orientation_both_rb.pack(side=tk.LEFT)
        self.orientation_original_rb = ttk.Radiobutton(orientation_frame, text="Original",
                                                       variable=self.orientation_var, value="original",
                                                       command=self._toggle_orientation_options)
        self.orientation_original_rb.pack(side=tk.LEFT, padx=5)
        self.orientation_hybrid_rb = ttk.Radiobutton(orientation_frame, text="Hybrid",
                                                     variable=self.orientation_var,
                                                     value="hybrid (stacked)",
                                                     command=self._toggle_orientation_options)
        self.orientation_hybrid_rb.pack(side=tk.LEFT, padx=(5, 0))
        self.orientation_hybrid_duo_rb = ttk.Radiobutton(orientation_frame, text="Hybrid Duo",
                                                         variable=self.orientation_var,
                                                         value="hybrid-duo (dual source)",
                                                         command=self._toggle_orientation_options)
        self.orientation_hybrid_duo_rb.pack(side=tk.LEFT, padx=(5, 0))
        self.aspect_ratio_frame = ttk.LabelFrame(geometry_group, text="Aspect Ratio", padding=10)
        self.aspect_ratio_frame.pack(fill=tk.X, pady=5)
        self.aspect_columns_frame = ttk.Frame(self.aspect_ratio_frame)
        self.horizontal_rb_frame = ttk.Frame(self.aspect_columns_frame)
        ttk.Label(self.horizontal_rb_frame, text="Horizontal").pack(anchor="w")
        ttk.Radiobutton(self.horizontal_rb_frame, text="16:9 (Widescreen)", variable=self.merged_aspect_var,
                        value="16:9", command=lambda: self._on_merged_aspect_change("16:9")).pack(anchor="w")
        ttk.Radiobutton(self.horizontal_rb_frame, text="5:4", variable=self.merged_aspect_var, value="5:4",
                        command=lambda: self._on_merged_aspect_change("5:4")).pack(anchor="w")
        ttk.Radiobutton(self.horizontal_rb_frame, text="4:3 (Classic TV)", variable=self.merged_aspect_var,
                        value="4:3", command=lambda: self._on_merged_aspect_change("4:3")).pack(anchor="w")
        self.vertical_rb_frame = ttk.Frame(self.aspect_columns_frame)
        ttk.Label(self.vertical_rb_frame, text="Vertical").pack(anchor="w")
        ttk.Radiobutton(self.vertical_rb_frame, text="9:16 (Shorts/Reels)", variable=self.merged_aspect_var,
                        value="9:16", command=lambda: self._on_merged_aspect_change("9:16")).pack(anchor="w")
        ttk.Radiobutton(self.vertical_rb_frame, text="4:5 (Instagram Post)", variable=self.merged_aspect_var,
                        value="4:5", command=lambda: self._on_merged_aspect_change("4:5")).pack(anchor="w")
        ttk.Radiobutton(self.vertical_rb_frame, text="3:4 (Social Post)", variable=self.merged_aspect_var,
                        value="3:4", command=lambda: self._on_merged_aspect_change("3:4")).pack(anchor="w")
        self.auto_rb_frame = ttk.Frame(self.aspect_columns_frame)
        ttk.Label(self.auto_rb_frame, text="Combined").pack(anchor="w")
        ttk.Radiobutton(self.auto_rb_frame, text="Auto (Follow Inputs)", variable=self.merged_aspect_var,
                        value="auto", command=lambda: self._on_merged_aspect_change("auto")).pack(anchor="w")
        self.hybrid_frame = ttk.Frame(geometry_group)
        self.hybrid_layout_frame = ttk.Frame(self.hybrid_frame)
        self.hybrid_layout_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(self.hybrid_layout_frame, text="Layout:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(self.hybrid_layout_frame, text="Auto", variable=self.hybrid_layout_var, value="auto",
                        command=lambda: (self._update_hybrid_ui_labels(),
                                         self._update_selected_jobs("hybrid_layout"))).pack(side=tk.LEFT)
        ttk.Radiobutton(self.hybrid_layout_frame, text="Stacked (Top/Bottom)", variable=self.hybrid_layout_var,
                        value="stacked", command=lambda: (self._update_hybrid_ui_labels(),
                                                          self._update_selected_jobs("hybrid_layout"))).pack(
            side=tk.LEFT, padx=5)
        ttk.Radiobutton(self.hybrid_layout_frame, text="Side-by-Side (Left/Right)",
                        variable=self.hybrid_layout_var, value="side_by_side",
                        command=lambda: (self._update_hybrid_ui_labels(),
                                         self._update_selected_jobs("hybrid_layout"))).pack(side=tk.LEFT)
        self.hybrid_swap_sources_cb = ttk.Checkbutton(
            self.hybrid_layout_frame, text="Swap video sources",
            variable=self.hybrid_swap_sources_var)
        self.hybrid_swap_sources_cb.pack(side=tk.LEFT, padx=(15, 0))
        ToolTip(self.hybrid_swap_sources_cb,
                "Exchange only the video feeds. Each position keeps its size, "
                "aspect, handling, zoom, offsets, and pad color. Audio stays "
                "with Video 1. Original/Adaptive sizes use the original pair.")
        self.hybrid_routing_label = ttk.Label(self.hybrid_frame)
        self.hybrid_routing_label.pack(fill=tk.X, pady=(0, 3))

        self.hybrid_sources_frame = ttk.LabelFrame(
            self.hybrid_frame, text="Video Sources", padding=5)
        self.hybrid_sources_frame.pack(fill=tk.X, pady=(0, 5))
        for position, label, path_var, suffix_var in (
                ("top", "Video 1", self.hybrid_top_path_var, self.hybrid_top_suffix_var),
                ("bottom", "Video 2", self.hybrid_bottom_path_var, self.hybrid_bot_suffix_var)):
            source_frame = ttk.LabelFrame(self.hybrid_sources_frame, text=label, padding=3)
            source_frame.pack(fill=tk.X, pady=2)
            if position == "top":
                self.top_file_frame = source_frame
            else:
                self.bot_file_frame = source_frame
            file_row = ttk.Frame(source_frame)
            file_row.pack(fill=tk.X)
            ttk.Label(file_row, text="File Override:").pack(side=tk.LEFT, padx=(0, 5))
            ttk.Entry(file_row, textvariable=path_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
            ttk.Button(file_row, text="Browse", width=7,
                       command=lambda pos=position: self._browse_hybrid_file(pos)).pack(
                           side=tk.LEFT, padx=(5, 0))
            ttk.Button(file_row, text="Clear", width=5,
                       command=lambda var=path_var: var.set("")).pack(side=tk.LEFT, padx=(5, 0))
            suffix_row = ttk.Frame(source_frame)
            suffix_row.pack(fill=tk.X, pady=(3, 0))
            ttk.Label(suffix_row, text="File Suffix:").pack(side=tk.LEFT, padx=(0, 5))
            suffix_entry = ttk.Entry(suffix_row, textvariable=suffix_var, width=10)
            suffix_entry.pack(side=tk.LEFT)
            if position == "top":
                self.hybrid_top_suffix_entry = suffix_entry
            else:
                self.hybrid_bot_suffix_entry = suffix_entry

        # === Composite Padding group ===
        self.composite_pad_frame = ttk.LabelFrame(
            self.hybrid_frame, text="Composite Padding", padding=5)
        self.composite_pad_frame.pack(fill=tk.X, pady=(5, 0))
        cp_row1 = ttk.Frame(self.composite_pad_frame)
        cp_row1.pack(fill=tk.X)
        self.hybrid_composite_pad_cb = ttk.Checkbutton(
            cp_row1, text="Pad composite to canvas (outer bars)",
            variable=self.hybrid_composite_pad_var)
        self.hybrid_composite_pad_cb.pack(side=tk.LEFT)
        ToolTip(self.hybrid_composite_pad_cb,
                "When on, each block keeps its own aspect ratio and the composite "
                "(stacked or side-by-side) is padded to fill the canvas from Canvas "
                "Aspect Ratio. Anchor picks the base position; Off X / Off Y shift "
                "the composite further. When off (default), the blocks absorb the "
                "extra space instead.")
        ttk.Label(cp_row1, text="Anchor:").pack(side=tk.LEFT, padx=(15, 5))
        self.composite_anchor_start_rb = ttk.Radiobutton(
            cp_row1, text="Start", variable=self.hybrid_composite_pad_anchor_var,
            value="start")
        self.composite_anchor_start_rb.pack(side=tk.LEFT)
        self.composite_anchor_center_rb = ttk.Radiobutton(
            cp_row1, text="Center", variable=self.hybrid_composite_pad_anchor_var,
            value="center")
        self.composite_anchor_center_rb.pack(side=tk.LEFT, padx=5)
        self.composite_anchor_end_rb = ttk.Radiobutton(
            cp_row1, text="End", variable=self.hybrid_composite_pad_anchor_var,
            value="end")
        self.composite_anchor_end_rb.pack(side=tk.LEFT)
        ttk.Label(cp_row1, text="Pad:").pack(side=tk.LEFT, padx=(15, 2))
        self.composite_pad_swatch = tk.Label(
            cp_row1, width=2, relief="solid",
            bg=self.hybrid_composite_pad_color_var.get())
        self.composite_pad_swatch.pack(side=tk.LEFT)
        self.composite_pad_btn = ttk.Button(
            cp_row1, text="..",
            command=lambda: self.choose_color(
                self.hybrid_composite_pad_color_var,
                self.composite_pad_swatch,
                "hybrid_composite_pad_color"), width=2)
        self.composite_pad_btn.pack(side=tk.LEFT, padx=(2, 0))
        cp_row2 = ttk.Frame(self.composite_pad_frame)
        cp_row2.pack(fill=tk.X, pady=(3, 0))
        ttk.Label(cp_row2, text="Units:").pack(side=tk.LEFT, padx=(0, 3))
        self.composite_units_frac_rb = ttk.Radiobutton(
            cp_row2, text="Frac", variable=self.hybrid_composite_offset_units_var,
            value="frac")
        self.composite_units_frac_rb.pack(side=tk.LEFT)
        self.composite_units_px_rb = ttk.Radiobutton(
            cp_row2, text="Px", variable=self.hybrid_composite_offset_units_var,
            value="px")
        self.composite_units_px_rb.pack(side=tk.LEFT, padx=(5, 15))
        self.composite_off_x_label = ttk.Label(
            cp_row2, text="Composite Off X (frac):")
        self.composite_off_x_label.pack(side=tk.LEFT, padx=(0, 2))
        self.composite_off_x_entry = ttk.Entry(
            cp_row2, textvariable=self.hybrid_composite_offset_x_var, width=6)
        self.composite_off_x_entry.pack(side=tk.LEFT, padx=(0, 8))
        self.composite_off_y_label = ttk.Label(
            cp_row2, text="Composite Off Y (frac):")
        self.composite_off_y_label.pack(side=tk.LEFT, padx=(0, 2))
        self.composite_off_y_entry = ttk.Entry(
            cp_row2, textvariable=self.hybrid_composite_offset_y_var, width=6)
        self.composite_off_y_entry.pack(side=tk.LEFT)
        ToolTip(self.composite_units_frac_rb,
                "Treat Off X / Y as fractions of the canvas dimension. "
                "0.1 = shift by 10% of canvas width (SBS) or height "
                "(stacked). On-screen position is identical at every "
                "render resolution.")
        ToolTip(self.composite_units_px_rb,
                "Treat Off X / Y as raw pixel counts. At 1080p a value "
                "of 100 shifts the composite 100px; at 2160p the same "
                "value shifts only 100px out of a larger canvas, so "
                "the on-screen fraction changes with resolution.")
        ToolTip(self.composite_anchor_start_rb,
                "Where the composite sits inside the padded canvas. Top/Center/Bottom "
                "for stacked layouts; Left/Center/Right for side-by-side.")
        ToolTip(self.composite_off_x_entry,
                "Horizontal shift from the anchor. Units are set by the "
                "Frac / Px toggle above. In Frac mode 0.1 = shift right "
                "by 10% of canvas width. In Px mode the value is a raw "
                "pixel count. Clamped to the pad range so the composite "
                "stays inside the canvas. Switching units does NOT "
                "convert the stored value.")
        ToolTip(self.composite_off_y_entry,
                "Vertical shift from the anchor. Units are set by the "
                "Frac / Px toggle above. In Frac mode 0.1 = shift down "
                "by 10% of canvas height. In Px mode the value is a raw "
                "pixel count. Clamped to the pad range so the composite "
                "stays inside the canvas. Switching units does NOT "
                "convert the stored value.")

        # === Block offset units (shared between top and bottom) ===
        self.block_offset_units_frame = ttk.Frame(self.hybrid_frame)
        self.block_offset_units_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(self.block_offset_units_frame,
                  text="Block offset units:").pack(side=tk.LEFT, padx=(0, 5))
        self.block_units_frac_rb = ttk.Radiobutton(
            self.block_offset_units_frame, text="Frac",
            variable=self.hybrid_block_offset_units_var, value="frac")
        self.block_units_frac_rb.pack(side=tk.LEFT)
        self.block_units_px_rb = ttk.Radiobutton(
            self.block_offset_units_frame, text="Px",
            variable=self.hybrid_block_offset_units_var, value="px")
        self.block_units_px_rb.pack(side=tk.LEFT, padx=(5, 0))
        ToolTip(self.block_units_frac_rb,
                "Treat per-block Off X / Off Y as fractions of the block's "
                "own width / height. 0.1 = shift 10% of the block dimension. "
                "On-screen position is identical at every render resolution. "
                "Applies to both the top/left and bottom/right blocks.")
        ToolTip(self.block_units_px_rb,
                "Treat per-block Off X / Off Y as raw pixel counts. Position "
                "shifts with the render resolution. Applies to both the "
                "top/left and bottom/right blocks.")

        self.top_video_frame = ttk.LabelFrame(self.hybrid_frame, text="Top Video", padding=5)
        self.top_video_frame.pack(fill=tk.X, pady=(5, 0))
        self._build_hybrid_aspect_row(self.top_video_frame, "top")
        top_aspect_frame = ttk.Frame(self.top_video_frame)
        top_aspect_frame.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(top_aspect_frame, text="Handling:").pack(side=tk.LEFT, padx=(0, 5))
        self.hybrid_top_crop_rb = ttk.Radiobutton(top_aspect_frame, text="Crop",
                                                  variable=self.hybrid_top_mode_var, value="crop",
                                                  command=lambda: (self._update_selected_jobs("hybrid_top_mode"),
                                                                   self._update_hybrid_block_states()))
        self.hybrid_top_crop_rb.pack(side=tk.LEFT)
        self.hybrid_top_pad_rb = ttk.Radiobutton(top_aspect_frame, text="Pad",
                                                 variable=self.hybrid_top_mode_var, value="pad",
                                                 command=lambda: (self._update_selected_jobs("hybrid_top_mode"),
                                                                  self._update_hybrid_block_states()))
        self.hybrid_top_pad_rb.pack(side=tk.LEFT, padx=5)
        self.hybrid_top_stretch_rb = ttk.Radiobutton(top_aspect_frame, text="Stretch",
                                                     variable=self.hybrid_top_mode_var, value="stretch",
                                                     command=lambda: (self._update_selected_jobs("hybrid_top_mode"),
                                                                      self._update_hybrid_block_states()))
        self.hybrid_top_stretch_rb.pack(side=tk.LEFT, padx=(5, 0))
        self.hybrid_top_smart_rb = ttk.Radiobutton(top_aspect_frame, text="Smart",
                                                   variable=self.hybrid_top_mode_var, value="smart",
                                                   command=lambda: (self._update_selected_jobs("hybrid_top_mode"),
                                                                    self._update_hybrid_block_states()))
        self.hybrid_top_smart_rb.pack(side=tk.LEFT, padx=5)
        ToolTip(self.hybrid_top_smart_rb,
                "Smart auto-selects Pad or Crop at encode time based on the aspect mismatch. "
                "Ratio < 1.5 -> Pad (bars). Ratio >= 1.5 -> Crop (content loss).")
        top_settings_frame = ttk.Frame(self.top_video_frame)
        top_settings_frame.pack(fill=tk.X, pady=(3, 0))
        ttk.Label(top_settings_frame, text="Off X:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_top_off_x_entry = ttk.Entry(top_settings_frame,
                                                textvariable=self.hybrid_top_offset_x_var, width=5)
        self.hybrid_top_off_x_entry.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(top_settings_frame, text="Off Y:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_top_off_y_entry = ttk.Entry(top_settings_frame,
                                                textvariable=self.hybrid_top_offset_y_var, width=5)
        self.hybrid_top_off_y_entry.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(top_settings_frame, text="Zoom:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_top_zoom_entry = ttk.Entry(top_settings_frame,
                                               textvariable=self.hybrid_top_zoom_var, width=5)
        self.hybrid_top_zoom_entry.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(top_settings_frame, text="Pad:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_top_pad_swatch = tk.Label(top_settings_frame, width=2, relief="solid",
                                              bg=self.hybrid_top_pad_color_var.get())
        self.hybrid_top_pad_swatch.pack(side=tk.LEFT)
        self.hybrid_top_pad_btn = ttk.Button(top_settings_frame, text="..",
                                             command=lambda: self.choose_color(
                                                 self.hybrid_top_pad_color_var,
                                                 self.hybrid_top_pad_swatch,
                                                 "hybrid_top_pad_color"), width=2)
        self.hybrid_top_pad_btn.pack(side=tk.LEFT, padx=(2, 0))
        ToolTip(self.hybrid_top_off_x_entry,
                "Shift the crop window (Crop) or the padded image (Pad) from "
                "center. Units set by the Block offset units toggle above. "
                "Positive X = right, negative = left. Ignored in Stretch mode.")
        ToolTip(self.hybrid_top_off_y_entry,
                "Shift the crop window (Crop) or the padded image (Pad) from "
                "center. Units set by the Block offset units toggle above. "
                "Positive Y = down, negative = up. Ignored in Stretch mode.")
        ToolTip(self.hybrid_top_zoom_entry,
                "Zoom factor for Crop mode. 1.0 = tightest crop, >1.0 zooms in further. "
                "Ignored in Pad and Stretch modes.")
        ToolTip(self.hybrid_top_pad_btn,
                "Pad color for this block. Only used in Pad mode.")
        self.bottom_video_frame = ttk.LabelFrame(self.hybrid_frame, text="Bottom Video", padding=5)
        self.bottom_video_frame.pack(fill=tk.X, pady=5)
        self._build_hybrid_aspect_row(self.bottom_video_frame, "bottom")
        bot_aspect_frame = ttk.Frame(self.bottom_video_frame)
        bot_aspect_frame.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(bot_aspect_frame, text="Handling:").pack(side=tk.LEFT, padx=(0, 5))
        self.hybrid_bot_crop_rb = ttk.Radiobutton(bot_aspect_frame, text="Crop",
                                                  variable=self.hybrid_bottom_mode_var, value="crop",
                                                  command=lambda: (self._update_selected_jobs("hybrid_bottom_mode"),
                                                                   self._update_hybrid_block_states()))
        self.hybrid_bot_crop_rb.pack(side=tk.LEFT)
        self.hybrid_bot_pad_rb = ttk.Radiobutton(bot_aspect_frame, text="Pad",
                                                 variable=self.hybrid_bottom_mode_var, value="pad",
                                                 command=lambda: (self._update_selected_jobs("hybrid_bottom_mode"),
                                                                  self._update_hybrid_block_states()))
        self.hybrid_bot_pad_rb.pack(side=tk.LEFT, padx=5)
        self.hybrid_bot_stretch_rb = ttk.Radiobutton(bot_aspect_frame, text="Stretch",
                                                     variable=self.hybrid_bottom_mode_var, value="stretch",
                                                     command=lambda: (self._update_selected_jobs("hybrid_bottom_mode"),
                                                                      self._update_hybrid_block_states()))
        self.hybrid_bot_stretch_rb.pack(side=tk.LEFT, padx=(5, 0))
        self.hybrid_bot_smart_rb = ttk.Radiobutton(bot_aspect_frame, text="Smart",
                                                   variable=self.hybrid_bottom_mode_var, value="smart",
                                                   command=lambda: (self._update_selected_jobs("hybrid_bottom_mode"),
                                                                    self._update_hybrid_block_states()))
        self.hybrid_bot_smart_rb.pack(side=tk.LEFT, padx=5)
        ToolTip(self.hybrid_bot_smart_rb,
                "Smart auto-selects Pad or Crop at encode time based on the aspect mismatch. "
                "Ratio < 1.5 -> Pad (bars). Ratio >= 1.5 -> Crop (content loss).")
        bot_settings_frame = ttk.Frame(self.bottom_video_frame)
        bot_settings_frame.pack(fill=tk.X, pady=(3, 0))
        ttk.Label(bot_settings_frame, text="Off X:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_bot_off_x_entry = ttk.Entry(bot_settings_frame,
                                                textvariable=self.hybrid_bottom_offset_x_var, width=5)
        self.hybrid_bot_off_x_entry.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(bot_settings_frame, text="Off Y:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_bot_off_y_entry = ttk.Entry(bot_settings_frame,
                                                textvariable=self.hybrid_bottom_offset_y_var, width=5)
        self.hybrid_bot_off_y_entry.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(bot_settings_frame, text="Zoom:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_bot_zoom_entry = ttk.Entry(bot_settings_frame,
                                               textvariable=self.hybrid_bottom_zoom_var, width=5)
        self.hybrid_bot_zoom_entry.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(bot_settings_frame, text="Pad:").pack(side=tk.LEFT, padx=(0, 2))
        self.hybrid_bot_pad_swatch = tk.Label(bot_settings_frame, width=2, relief="solid",
                                              bg=self.hybrid_bottom_pad_color_var.get())
        self.hybrid_bot_pad_swatch.pack(side=tk.LEFT)
        self.hybrid_bot_pad_btn = ttk.Button(bot_settings_frame, text="..",
                                             command=lambda: self.choose_color(
                                                 self.hybrid_bottom_pad_color_var,
                                                 self.hybrid_bot_pad_swatch,
                                                 "hybrid_bottom_pad_color"), width=2)
        self.hybrid_bot_pad_btn.pack(side=tk.LEFT, padx=(2, 0))
        ToolTip(self.hybrid_bot_off_x_entry,
                "Shift the crop window (Crop) or the padded image (Pad) from "
                "center. Units set by the Block offset units toggle above. "
                "Positive X = right, negative = left. Ignored in Stretch mode.")
        ToolTip(self.hybrid_bot_off_y_entry,
                "Shift the crop window (Crop) or the padded image (Pad) from "
                "center. Units set by the Block offset units toggle above. "
                "Positive Y = down, negative = up. Ignored in Stretch mode.")
        ToolTip(self.hybrid_bot_zoom_entry,
                "Zoom factor for Crop mode. 1.0 = tightest crop, >1.0 zooms in further. "
                "Ignored in Pad and Stretch modes.")
        ToolTip(self.hybrid_bot_pad_btn,
                "Pad color for this block. Only used in Pad mode.")
        aspect_handling_frame = ttk.Frame(geometry_group)
        aspect_handling_frame.pack(fill=tk.X, pady=(5, 2))
        ttk.Label(aspect_handling_frame, text="Handling:").pack(side=tk.LEFT, padx=(0, 5))
        self.aspect_crop_rb = ttk.Radiobutton(aspect_handling_frame, text="Crop (Fill)",
                                              variable=self.aspect_mode_var, value="crop",
                                              command=self._toggle_upscale_options)
        self.aspect_crop_rb.pack(side=tk.LEFT)
        self.aspect_pad_rb = ttk.Radiobutton(aspect_handling_frame, text="Pad (Fit)",
                                             variable=self.aspect_mode_var, value="pad",
                                             command=self._toggle_upscale_options)
        self.aspect_pad_rb.pack(side=tk.LEFT, padx=(5, 2))
        self.pad_color_swatch = tk.Label(aspect_handling_frame, width=2, relief="solid",
                                         bg=self.pad_color_var.get())
        self.pad_color_swatch.pack(side=tk.LEFT)
        self.pad_color_btn = ttk.Button(aspect_handling_frame, text="..",
                                        command=lambda: self.choose_color(self.pad_color_var,
                                                                          self.pad_color_swatch, "pad_color"),
                                        width=2)
        self.pad_color_btn.pack(side=tk.LEFT, padx=(0, 5))
        self.aspect_stretch_rb = ttk.Radiobutton(aspect_handling_frame, text="Stretch",
                                                 variable=self.aspect_mode_var, value="stretch",
                                                 command=self._toggle_upscale_options)
        self.aspect_stretch_rb.pack(side=tk.LEFT)
        aspect_bg_frame = ttk.Frame(geometry_group)
        aspect_bg_frame.pack(fill=tk.X, pady=(2, 5))
        ttk.Label(aspect_bg_frame, text="Background:").pack(side=tk.LEFT, padx=(0, 5))
        self.aspect_blur_cb = ttk.Checkbutton(aspect_bg_frame, text="Blur (Bg)",
                                              variable=self.aspect_blur_var,
                                              command=self._toggle_upscale_options)
        self.aspect_blur_cb.pack(side=tk.LEFT)
        self.aspect_pixelate_cb = ttk.Checkbutton(aspect_bg_frame, text="Pixelate (Bg)",
                                                  variable=self.aspect_pixelate_var,
                                                  command=self._toggle_upscale_options)
        self.aspect_pixelate_cb.pack(side=tk.LEFT, padx=5)
        self.aspect_ambient_cb = ttk.Checkbutton(aspect_bg_frame, text="Ambient (Glow)",
                                                 variable=self.aspect_ambient_var,
                                                 command=self._toggle_upscale_options)
        self.aspect_ambient_cb.pack(side=tk.LEFT)
        ttk.Label(aspect_bg_frame, text="Engine:").pack(side=tk.LEFT, padx=(10, 2))
        self.ambient_engine_combo = ttk.Combobox(
            aspect_bg_frame, textvariable=self.ambient_engine_var,
            values=["gpu", "cpu"], width=5, state="readonly")
        self.ambient_engine_combo.pack(side=tk.LEFT)
        ToolTip(self.ambient_engine_combo,
                "gpu = Fast CUDA blur (scale_cuda downscale + bicubic upscale). "
                "Roughly 10-100x faster than legacy gblur. "
                "cpu = Legacy CPU gblur + full-res blend/overlay. "
                "Pixel-identical to v8.41 but very slow on 4K.")
        aspect_params_frame = ttk.Frame(geometry_group)
        aspect_params_frame.pack(fill=tk.X, pady=(0, 5))
        ap_row1 = ttk.Frame(aspect_params_frame)
        ap_row1.pack(fill=tk.X, pady=1)
        ttk.Label(ap_row1, text="Mult:").pack(side=tk.LEFT, padx=(0, 2))
        self.pixelate_multiplier_entry = ttk.Entry(ap_row1, textvariable=self.pixelate_multiplier_var, width=3)
        self.pixelate_multiplier_entry.pack(side=tk.LEFT)
        ttk.Label(ap_row1, text="Dark:").pack(side=tk.LEFT, padx=(8, 2))
        self.pixelate_brightness_entry = ttk.Entry(ap_row1, textvariable=self.pixelate_brightness_var, width=4)
        self.pixelate_brightness_entry.pack(side=tk.LEFT)
        ttk.Label(ap_row1, text="Sat:").pack(side=tk.LEFT, padx=(8, 2))
        self.pixelate_saturation_entry = ttk.Entry(ap_row1, textvariable=self.pixelate_saturation_var, width=3)
        self.pixelate_saturation_entry.pack(side=tk.LEFT)
        ttk.Label(ap_row1, text="Sigma:").pack(side=tk.LEFT, padx=(8, 2))
        self.blur_sigma_entry = ttk.Entry(ap_row1, textvariable=self.blur_sigma_var, width=3)
        self.blur_sigma_entry.pack(side=tk.LEFT)
        ap_row2 = ttk.Frame(aspect_params_frame)
        ap_row2.pack(fill=tk.X, pady=1)
        ttk.Label(ap_row2, text="Steps:").pack(side=tk.LEFT, padx=(0, 2))
        self.blur_steps_entry = ttk.Entry(ap_row2, textvariable=self.blur_steps_var, width=2)
        self.blur_steps_entry.pack(side=tk.LEFT)
        ttk.Label(ap_row2, text="Spread:").pack(side=tk.LEFT, padx=(8, 2))
        self.ambient_spread_entry = ttk.Entry(ap_row2, textvariable=self.ambient_spread_var, width=3)
        self.ambient_spread_entry.pack(side=tk.LEFT)
        self.video_off_x_label = ttk.Label(ap_row2, text="X-Off:")
        self.video_off_x_label.pack(side=tk.LEFT, padx=(12, 2))
        self.video_offset_x_entry = ttk.Entry(ap_row2, textvariable=self.video_offset_x_var, width=4)
        self.video_offset_x_entry.pack(side=tk.LEFT)
        self.video_off_y_label = ttk.Label(ap_row2, text="Y-Off:")
        self.video_off_y_label.pack(side=tk.LEFT, padx=(8, 2))
        self.video_offset_y_entry = ttk.Entry(ap_row2, textvariable=self.video_offset_y_var, width=4)
        self.video_offset_y_entry.pack(side=tk.LEFT)
        ttk.Label(ap_row2, text="Units:").pack(side=tk.LEFT, padx=(8, 2))
        self.video_units_frac_rb = ttk.Radiobutton(
            ap_row2, text="Frac", variable=self.video_offset_units_var,
            value="frac")
        self.video_units_frac_rb.pack(side=tk.LEFT)
        self.video_units_px_rb = ttk.Radiobutton(
            ap_row2, text="Px", variable=self.video_offset_units_var, value="px")
        self.video_units_px_rb.pack(side=tk.LEFT, padx=(5, 0))
        ToolTip(self.video_units_frac_rb,
                "Treat X-Off / Y-Off as fractions of the canvas dimension. "
                "0.1 = shift 10% of canvas width or height. On-screen "
                "position is identical at every render resolution.")
        ToolTip(self.video_units_px_rb,
                "Treat X-Off / Y-Off as raw pixel counts. Position scales "
                "with the render resolution.")
        quality_group = ttk.LabelFrame(parent, text="Format & Quality", padding=10)
        quality_group.pack(fill=tk.X, pady=(5, 5))
        resolution_options_frame = ttk.Frame(quality_group)
        resolution_options_frame.pack(fill=tk.X)
        ttk.Label(resolution_options_frame, text="Resolution:").pack(side=tk.LEFT, padx=(0, 5))
        self.rb_original = ttk.Radiobutton(resolution_options_frame, text="Original",
                                           variable=self.resolution_var, value="original",
                                           command=lambda: self._update_selected_jobs("resolution"))
        self.rb_original.pack(side=tk.LEFT)
        self.rb_144p = ttk.Radiobutton(resolution_options_frame, text="144p",
                                       variable=self.resolution_var, value="144p",
                                       command=lambda: self._update_selected_jobs("resolution"))
        self.rb_144p.pack(side=tk.LEFT)
        self.rb_240p = ttk.Radiobutton(resolution_options_frame, text="240p",
                                       variable=self.resolution_var, value="240p",
                                       command=lambda: self._update_selected_jobs("resolution"))
        self.rb_240p.pack(side=tk.LEFT)
        self.rb_360p = ttk.Radiobutton(resolution_options_frame, text="360p",
                                       variable=self.resolution_var, value="360p",
                                       command=lambda: self._update_selected_jobs("resolution"))
        self.rb_360p.pack(side=tk.LEFT)
        self.rb_480p = ttk.Radiobutton(resolution_options_frame, text="480p",
                                       variable=self.resolution_var, value="480p",
                                       command=lambda: self._update_selected_jobs("resolution"))
        self.rb_480p.pack(side=tk.LEFT)
        self.rb_720p = ttk.Radiobutton(resolution_options_frame, text="720p",
                                       variable=self.resolution_var, value="720p",
                                       command=lambda: self._update_selected_jobs("resolution"))
        self.rb_720p.pack(side=tk.LEFT)
        self.rb_1080p = ttk.Radiobutton(resolution_options_frame, text="1080p",
                                        variable=self.resolution_var, value="1080p",
                                        command=lambda: self._update_selected_jobs("resolution"))
        self.rb_1080p.pack(side=tk.LEFT, padx=5)
        self.rb_2160p = ttk.Radiobutton(resolution_options_frame, text="2160p",
                                        variable=self.resolution_var, value="2160p",
                                        command=lambda: self._update_selected_jobs("resolution"))
        self.rb_2160p.pack(side=tk.LEFT)
        self.rb_4320p = ttk.Radiobutton(resolution_options_frame, text="4320p",
                                        variable=self.resolution_var, value="4320p",
                                        command=lambda: self._update_selected_jobs("resolution"))
        self.rb_4320p.pack(side=tk.LEFT, padx=5)
        upscale_frame = ttk.Frame(quality_group)
        upscale_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(upscale_frame, text="Upscale Algo:").pack(side=tk.LEFT, padx=(0, 5))
        self.upscale_algo_combo = ttk.Combobox(upscale_frame, textvariable=self.upscale_algo_var,
                                               values=["nearest", "bilinear", "bicubic", "lanczos", "spline36"],
                                               width=14, state="readonly")
        self.upscale_algo_combo.pack(side=tk.LEFT)
        self.upscale_algo_combo.bind("<<ComboboxSelected>>",
                                     lambda e: self._update_selected_jobs("upscale_algo"))
        # v8.59 MULTI-STAGE SUPERRES TOGGLE
        # Sits on the Upscale Algo row because it only affects the two
        # AI upscalers (nvvfx-superres / ngx-vsr). Checked = chain two
        # passes for >2x ratios (v8.28+ behavior). Unchecked = attempt
        # the whole jump in a single superres pass, past the AI
        # upscaler's rated ~2x ceiling.
        self.multi_stage_superres_check = ttk.Checkbutton(
            upscale_frame, text="Multi-stage SuperRes (>2x)",
            variable=self.multi_stage_superres_var,
            command=lambda: [self._update_multi_stage_options(),
                             self._update_selected_jobs("multi_stage_superres")])
        self.multi_stage_superres_check.pack(side=tk.LEFT, padx=(15, 0))
        ToolTip(self.multi_stage_superres_check,
                "On: when the requested upscale exceeds ~2x (e.g. 1080p to 8K), "
                "chain two NVVFX SuperRes / NGX VSR passes (source -> half target "
                "-> target). Every pixel is touched by the AI upscaler, and the "
                "job is promoted to the nvencc_with_ffmpeg backend for the "
                "intermediate FFmpeg pass.\n"
                "Off: attempt the full jump in a single superres pass. Faster, "
                "but ratios beyond ~2x are past the AI upscaler's rated ceiling "
                "and may fail or degrade. Only affects nvvfx-superres / ngx-vsr.")
        # v8.59 SUPER-RES SUPERGROUP
        # Everything AI-upscaler related lives in one bordered group that
        # sits directly UNDER the Upscale Algo row: the NVVFX SuperRes
        # Mode / NGX VSR Quality row, then the Multi-stage Upscaling box
        # (shown while the "Multi-stage SuperRes (>2x)" checkbox above is
        # output format section has claimed its slot after it.
        superres_frame = ttk.LabelFrame(quality_group, text="Super Resolution & AI Upscaling",
                                        padding=5)
        superres_frame.pack(fill=tk.X, pady=(5, 0))
        sres_row1 = ttk.Frame(superres_frame)
        sres_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(sres_row1, text="NVVFX SuperRes Mode:").pack(side=tk.LEFT, padx=(0, 5))
        # v8.59: labelled entries. The stored option stays the bare "0"/"1"
        # that NVEncC receives as superres-mode (see the selection handler).
        self.superres_mode_combo = ttk.Combobox(
            sres_row1, textvariable=self.nvenc_superres_mode_var,
            values=stage_level_display_options("nvvfx-superres"),
            width=22, state="readonly")
        self.superres_mode_combo.pack(side=tk.LEFT)
        self.superres_mode_combo.bind(
            "<<ComboboxSelected>>", self._on_superres_mode_selected)
        ToolTip(self.superres_mode_combo, NVVFX_SUPERRES_MODE_NOTE)
        ttk.Label(sres_row1, text="NGX VSR Quality:").pack(side=tk.LEFT, padx=(15, 5))
        # v8.59: the dropdown shows what each quality level costs and
        # buys; the stored option stays the bare number that NVEncC's
        # vsr-quality wants (see _on_ngx_vsr_quality_selected).
        self.ngx_vsr_quality_combo = ttk.Combobox(
            sres_row1, textvariable=self.nvenc_ngx_vsr_quality_var,
            values=stage_level_display_options("ngx-vsr"),
            width=42, state="readonly")
        self.ngx_vsr_quality_combo.pack(side=tk.LEFT)
        self.ngx_vsr_quality_combo.bind(
            "<<ComboboxSelected>>", self._on_ngx_vsr_quality_selected)
        ToolTip(self.ngx_vsr_quality_combo, NGX_VSR_LEVEL_NOTE)
        # Show the descriptive label for the stored default right away.
        self._sync_ngx_quality_display()
        # v8.59 NVVFX SUPERRES STRENGTH
        # Second parameter of the same filter: superres-strength is a
        # 0.0-1.0 float, entered as free text behind a Specify checkbox.
        # Unticked = the token is omitted from --vpp-resize entirely and
        # NVEncC's own default applies.
        sres_row1b = ttk.Frame(superres_frame)
        sres_row1b.pack(fill=tk.X, pady=(0, 2))
        self.nvenc_superres_strength_specify_check = ttk.Checkbutton(
            sres_row1b, text="Specify",
            variable=self.nvenc_superres_strength_specify_var)
        self.nvenc_superres_strength_specify_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(sres_row1b, text="NVVFX SuperRes Strength:").pack(side=tk.LEFT, padx=(0, 5))
        self.nvenc_superres_strength_entry = ttk.Entry(
            sres_row1b, textvariable=self.nvenc_superres_strength_var, width=8)
        self.nvenc_superres_strength_entry.pack(side=tk.LEFT)
        self.nvenc_superres_strength_entry.bind(
            "<FocusOut>", lambda e: self._commit_main_strength())
        self.nvenc_superres_strength_entry.bind(
            "<Return>", lambda e: self._commit_main_strength())
        ttk.Label(sres_row1b, text="0.0 - 1.0").pack(side=tk.LEFT, padx=(6, 0))
        ToolTip(self.nvenc_superres_strength_entry, NVVFX_SUPERRES_STRENGTH_NOTE)
        ToolTip(self.nvenc_superres_strength_specify_check,
                "Send superres-strength for every NVVFX SuperRes pass. "
                "When unticked the parameter is omitted and NVEncC uses its "
                "own default, which is the behavior of earlier versions.")
        self._sync_superres_strength_controls()
        # v8.59 MULTI-STAGE UPSCALING BOX
        # Sits inside this group, directly under the NVVFX SuperRes Mode /
        # NGX VSR Quality row and directly above the denoise row, so it is
        # visually adjacent to the "Multi-stage SuperRes (>2x)" checkbox on
        # the Upscale Algo row. _update_multi_stage_options() packs or
        # forgets the whole box, so it is visible only while that checkbox
        # is on.
        self.multi_stage_frame = ttk.LabelFrame(
            superres_frame, text="Multi-stage Upscaling", padding=5)
        _stage_opts = [STAGE_UPSCALE_INHERIT_LABEL] + list(STAGE_UPSCALE_ALGOS)
        ms_row1 = ttk.Frame(self.multi_stage_frame)
        ms_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(ms_row1, text="Stage 1 Algo:").pack(side=tk.LEFT, padx=(0, 5))
        self.stage1_algo_combo = ttk.Combobox(
            ms_row1, textvariable=self.stage1_upscale_algo_var,
            values=_stage_opts, width=20, state="readonly")
        self.stage1_algo_combo.pack(side=tk.LEFT)
        self.stage1_algo_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: self._update_selected_jobs("stage1_upscale_algo"))
        ttk.Label(ms_row1, text="Level:").pack(side=tk.LEFT, padx=(10, 5))
        self.stage1_level_combo = ttk.Combobox(
            ms_row1, textvariable=self.stage1_upscale_level_var,
            values=[STAGE_UPSCALE_INHERIT_LABEL], width=26, state="readonly")
        self.stage1_level_combo.pack(side=tk.LEFT)
        self.stage1_level_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: self._on_stage_level_selected(
                self.stage1_upscale_algo_var, self.stage1_upscale_level_var,
                self.stage1_level_combo))
        # NVVFX SuperRes strength for stage 1: tick Specify to override the
        # main strength for this hop only, otherwise it inherits.
        self.stage1_strength_specify_check = ttk.Checkbutton(
            ms_row1, text="Strength:",
            variable=self.stage1_upscale_strength_specify_var,
            command=lambda: [self._update_multi_stage_options(),
                             self._update_selected_jobs('stage1_upscale_strength')])
        self.stage1_strength_specify_check.pack(side=tk.LEFT, padx=(10, 2))
        self.stage1_strength_entry = ttk.Entry(
            ms_row1, textvariable=self.stage1_upscale_strength_var, width=6)
        self.stage1_strength_entry.pack(side=tk.LEFT)
        self.stage1_strength_entry.bind(
            "<FocusOut>", lambda e: self._commit_stage_strength(
                self.stage1_upscale_strength_specify_var,
                self.stage1_upscale_strength_var, 'stage1_upscale_strength'))
        self.stage1_strength_entry.bind(
            "<Return>", lambda e: self._commit_stage_strength(
                self.stage1_upscale_strength_specify_var,
                self.stage1_upscale_strength_var, 'stage1_upscale_strength'))
        ToolTip(self.stage1_strength_entry, NVVFX_SUPERRES_STRENGTH_NOTE)
        ms_row2 = ttk.Frame(self.multi_stage_frame)
        ms_row2.pack(fill=tk.X, pady=(2, 2))
        ttk.Label(ms_row2, text="Stage 2 Algo:").pack(side=tk.LEFT, padx=(0, 5))
        self.stage2_algo_combo = ttk.Combobox(
            ms_row2, textvariable=self.stage2_upscale_algo_var,
            values=_stage_opts, width=20, state="readonly")
        self.stage2_algo_combo.pack(side=tk.LEFT)
        self.stage2_algo_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: self._update_selected_jobs("stage2_upscale_algo"))
        ttk.Label(ms_row2, text="Level:").pack(side=tk.LEFT, padx=(10, 5))
        self.stage2_level_combo = ttk.Combobox(
            ms_row2, textvariable=self.stage2_upscale_level_var,
            values=[STAGE_UPSCALE_INHERIT_LABEL], width=26, state="readonly")
        self.stage2_level_combo.pack(side=tk.LEFT)
        self.stage2_level_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: self._on_stage_level_selected(
                self.stage2_upscale_algo_var, self.stage2_upscale_level_var,
                self.stage2_level_combo))
        self.stage2_strength_specify_check = ttk.Checkbutton(
            ms_row2, text="Strength:",
            variable=self.stage2_upscale_strength_specify_var,
            command=lambda: [self._update_multi_stage_options(),
                             self._update_selected_jobs('stage2_upscale_strength')])
        self.stage2_strength_specify_check.pack(side=tk.LEFT, padx=(10, 2))
        self.stage2_strength_entry = ttk.Entry(
            ms_row2, textvariable=self.stage2_upscale_strength_var, width=6)
        self.stage2_strength_entry.pack(side=tk.LEFT)
        self.stage2_strength_entry.bind(
            "<FocusOut>", lambda e: self._commit_stage_strength(
                self.stage2_upscale_strength_specify_var,
                self.stage2_upscale_strength_var, 'stage2_upscale_strength'))
        self.stage2_strength_entry.bind(
            "<Return>", lambda e: self._commit_stage_strength(
                self.stage2_upscale_strength_specify_var,
                self.stage2_upscale_strength_var, 'stage2_upscale_strength'))
        ToolTip(self.stage2_strength_entry, NVVFX_SUPERRES_STRENGTH_NOTE)
        ms_row3 = ttk.Frame(self.multi_stage_frame)
        ms_row3.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(ms_row3, text=(
            "Stage 1 scales the source to half the final target, then Stage 2 "
            "takes it to the requested resolution. \"Same as main control\" "
            "inherits the Upscale Algo, NVVFX SuperRes Mode, superres-strength, "
            "and NGX VSR Quality settings above. Levels and strengths apply to "
            "the AI upscalers only."),
            wraplength=760, justify=tk.LEFT).pack(side=tk.LEFT)
        ToolTip(self.stage1_algo_combo,
                "Algorithm for the intermediate hop. Classical algorithms "
                "(nearest, bilinear, bicubic, lanczos, spline36) are scaled by "
                "FFmpeg; nvvfx-superres / ngx-vsr run a dedicated NVEncC "
                "superres prepass. No level applies to the classical ones.")
        ToolTip(self.stage1_level_combo,
                "Level for Stage 1 when it uses an AI upscaler.\n"
                "\"Same as main control\" inherits the settings above.\n\n"
                + NVVFX_SUPERRES_MODE_NOTE + "\n\n" + NGX_VSR_LEVEL_NOTE)
        ToolTip(self.stage2_algo_combo,
                "Algorithm for the final hop, which NVEncC performs while "
                "encoding. \"Same as main control\" uses the Upscale Algo "
                "dropdown above.")
        ToolTip(self.stage2_level_combo,
                "Level for Stage 2 when it uses an AI upscaler.\n"
                "\"Same as main control\" inherits the settings above.\n\n"
                + NVVFX_SUPERRES_MODE_NOTE + "\n\n" + NGX_VSR_LEVEL_NOTE)

        # -------------------------------------------------------------
        # DENOISE GROUP
        # -------------------------------------------------------------
        denoise_group = ttk.LabelFrame(quality_group, text="Video Denoising (NVEncC)", padding=5)
        denoise_group.pack(fill=tk.X, pady=(5, 0))

        # Preset Row
        d_row_preset = ttk.Frame(denoise_group)
        d_row_preset.pack(fill=tk.X, pady=(2, 5))
        ttk.Label(d_row_preset, text="Denoising Preset:").pack(side=tk.LEFT, padx=(0, 5))
        self.denoise_preset_var = tk.StringVar(value="Custom")
        self.denoise_preset_combo = ttk.Combobox(
            d_row_preset, textvariable=self.denoise_preset_var,
            values=list(DENOISE_PRESETS.keys()), state="readonly", width=35)
        self.denoise_preset_combo.pack(side=tk.LEFT)
        self.denoise_preset_combo.bind("<<ComboboxSelected>>", self._apply_denoise_preset)

        # Row 1: NVVFX (AI) and Vulkan
        d_row1 = ttk.Frame(denoise_group)
        d_row1.pack(fill=tk.X, pady=(2, 2))
        self.nvvfx_denoise_check = ttk.Checkbutton(d_row1, text="AI Video Denoising",
                                                   variable=self.nvenc_nvvfx_denoise_var,
                                                   command=lambda: self._update_selected_jobs("nvenc_nvvfx_denoise"))
        self.nvvfx_denoise_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(d_row1, text="Strength:").pack(side=tk.LEFT, padx=(5, 5))
        self.nvvfx_denoise_strength_combo = ttk.Combobox(
            d_row1, textvariable=self.nvenc_nvvfx_denoise_strength_var,
            values=["0", "1"], width=4, state="disabled")
        self.nvvfx_denoise_strength_combo.pack(side=tk.LEFT, padx=(0, 15))
        self.nvvfx_denoise_strength_combo.bind(
            "<<ComboboxSelected>>", lambda e: self._update_selected_jobs("nvenc_nvvfx_denoise_strength"))
        self.ffmpeg_denoise_vulkan_check = ttk.Checkbutton(d_row1, text="FFmpeg Vulkan Denoise",
                                                           variable=self.ffmpeg_denoise_vulkan_var,
                                                           command=lambda: self._update_selected_jobs("ffmpeg_denoise_vulkan"))
        self.ffmpeg_denoise_vulkan_check.pack(side=tk.LEFT)

        # Row 2: KNN
        d_row2 = ttk.Frame(denoise_group)
        d_row2.pack(fill=tk.X, pady=(2, 2))
        self.knn_denoise_check = ttk.Checkbutton(d_row2, text="KNN", variable=self.nvenc_denoise_knn_var,
                                                 command=lambda: self._update_selected_jobs("nvenc_denoise_knn"))
        self.knn_denoise_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(d_row2, text="Radius:").pack(side=tk.LEFT, padx=(5, 5))
        self.knn_radius_entry = ttk.Entry(d_row2, textvariable=self.nvenc_denoise_knn_radius_var, width=5)
        self.knn_radius_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row2, text="Strength:").pack(side=tk.LEFT, padx=(5, 5))
        self.knn_strength_entry = ttk.Entry(d_row2, textvariable=self.nvenc_denoise_knn_strength_var, width=6)
        self.knn_strength_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row2, text="Lerp:").pack(side=tk.LEFT, padx=(5, 5))
        self.knn_lerp_entry = ttk.Entry(d_row2, textvariable=self.nvenc_denoise_knn_lerp_var, width=6)
        self.knn_lerp_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row2, text="Th.Lerp:").pack(side=tk.LEFT, padx=(5, 5))
        self.knn_th_lerp_entry = ttk.Entry(d_row2, textvariable=self.nvenc_denoise_knn_th_lerp_var, width=6)
        self.knn_th_lerp_entry.pack(side=tk.LEFT)

        # Row 3: PMD
        d_row3 = ttk.Frame(denoise_group)
        d_row3.pack(fill=tk.X, pady=(2, 2))
        self.pmd_denoise_check = ttk.Checkbutton(d_row3, text="PMD", variable=self.nvenc_denoise_pmd_var,
                                                 command=lambda: self._update_selected_jobs("nvenc_denoise_pmd"))
        self.pmd_denoise_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(d_row3, text="Apply Count:").pack(side=tk.LEFT, padx=(5, 5))
        self.pmd_apply_count_entry = ttk.Entry(d_row3, textvariable=self.nvenc_denoise_pmd_apply_count_var, width=5)
        self.pmd_apply_count_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row3, text="Strength:").pack(side=tk.LEFT, padx=(5, 5))
        self.pmd_strength_entry = ttk.Entry(d_row3, textvariable=self.nvenc_denoise_pmd_strength_var, width=8)
        self.pmd_strength_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row3, text="Threshold:").pack(side=tk.LEFT, padx=(5, 5))
        self.pmd_threshold_entry = ttk.Entry(d_row3, textvariable=self.nvenc_denoise_pmd_threshold_var, width=8)
        self.pmd_threshold_entry.pack(side=tk.LEFT)

        # Row 4: NLMeans & DCT
        d_row4 = ttk.Frame(denoise_group)
        d_row4.pack(fill=tk.X, pady=(2, 2))
        self.nlmeans_denoise_check = ttk.Checkbutton(d_row4, text="NLMeans", variable=self.nvenc_denoise_nlmeans_var,
                                                     command=lambda: self._update_selected_jobs("nvenc_denoise_nlmeans"))
        self.nlmeans_denoise_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(d_row4, text="Sigma:").pack(side=tk.LEFT, padx=(2, 2))
        self.nlmeans_sigma_entry = ttk.Entry(d_row4, textvariable=self.nvenc_denoise_nlmeans_sigma_var, width=6)
        self.nlmeans_sigma_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row4, text="H:").pack(side=tk.LEFT, padx=(2, 2))
        self.nlmeans_h_entry = ttk.Entry(d_row4, textvariable=self.nvenc_denoise_nlmeans_h_var, width=6)
        self.nlmeans_h_entry.pack(side=tk.LEFT, padx=(0, 15))

        self.dct_denoise_check = ttk.Checkbutton(d_row4, text="DCT", variable=self.nvenc_denoise_dct_var,
                                                 command=lambda: self._update_selected_jobs("nvenc_denoise_dct"))
        self.dct_denoise_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(d_row4, text="Step:").pack(side=tk.LEFT, padx=(2, 2))
        self.dct_step_entry = ttk.Entry(d_row4, textvariable=self.nvenc_denoise_dct_step_var, width=4)
        self.dct_step_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row4, text="Sigma:").pack(side=tk.LEFT, padx=(2, 2))
        self.dct_sigma_entry = ttk.Entry(d_row4, textvariable=self.nvenc_denoise_dct_sigma_var, width=6)
        self.dct_sigma_entry.pack(side=tk.LEFT)

        # Row 5: FFT3D & Conv3D
        d_row5 = ttk.Frame(denoise_group)
        d_row5.pack(fill=tk.X, pady=(2, 2))
        self.fft3d_denoise_check = ttk.Checkbutton(d_row5, text="FFT3D", variable=self.nvenc_denoise_fft3d_var,
                                                   command=lambda: self._update_selected_jobs("nvenc_denoise_fft3d"))
        self.fft3d_denoise_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(d_row5, text="Sigma:").pack(side=tk.LEFT, padx=(2, 2))
        self.fft3d_sigma_entry = ttk.Entry(d_row5, textvariable=self.nvenc_denoise_fft3d_sigma_var, width=6)
        self.fft3d_sigma_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(d_row5, text="Amount:").pack(side=tk.LEFT, padx=(2, 2))
        self.fft3d_amount_entry = ttk.Entry(d_row5, textvariable=self.nvenc_denoise_fft3d_amount_var, width=6)
        self.fft3d_amount_entry.pack(side=tk.LEFT, padx=(0, 15))

        self.conv3d_denoise_check = ttk.Checkbutton(d_row5, text="Conv3D", variable=self.nvenc_denoise_conv3d_var,
                                                    command=lambda: self._update_selected_jobs("nvenc_denoise_conv3d"))
        self.conv3d_denoise_check.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(d_row5, text="Matrix:").pack(side=tk.LEFT, padx=(2, 2))
        self.conv3d_matrix_combo = ttk.Combobox(
            d_row5, textvariable=self.nvenc_denoise_conv3d_matrix_var,
            values=["standard", "simple"], width=8, state="disabled")
        self.conv3d_matrix_combo.pack(side=tk.LEFT, padx=(0, 10))
        self.conv3d_matrix_combo.bind(
            "<<ComboboxSelected>>", lambda e: self._update_selected_jobs("nvenc_denoise_conv3d_matrix"))
        self.conv3d_fast_check = ttk.Checkbutton(d_row5, text="Fast", variable=self.nvenc_denoise_conv3d_fast_var,
                                                 command=lambda: self._update_selected_jobs("nvenc_denoise_conv3d_fast"))
        self.conv3d_fast_check.pack(side=tk.LEFT)

        output_format_frame = ttk.Frame(quality_group)
        output_format_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(output_format_frame, text="Output Format:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(output_format_frame, text="SDR", variable=self.output_format_var, value="sdr",
                        command=self._on_output_format_change).pack(side=tk.LEFT)
        ttk.Radiobutton(output_format_frame, text="HDR", variable=self.output_format_var, value="hdr",
                        command=self._on_output_format_change).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(output_format_frame, text="Dolby Vision",
                        variable=self.output_format_var, value="dolby_vision",
                        command=self._on_output_format_change).pack(side=tk.LEFT, padx=5)
        color_preset_frame = ttk.Frame(quality_group)
        color_preset_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(color_preset_frame, text="Color Space:").pack(side=tk.LEFT, padx=(0, 5))
        self.color_preset_combo = ttk.Combobox(color_preset_frame, width=26, state="readonly")
        self.color_preset_combo.pack(side=tk.LEFT)
        self.color_preset_combo.bind("<<ComboboxSelected>>", self._on_color_preset_selected)
        ToolTip(self.color_preset_combo,
                "SDR: BT.709 (default), BT.601 NTSC/PAL (legacy), sRGB (web), BT.2020 SDR (advanced).\n"
                "HDR: BT.2020 PQ (HDR10) or BT.2020 HLG.\n"
                "All settings tag the output with -color_primaries/-color_trc/-colorspace/-color_range.")
        self.dynamic_format_container = ttk.Frame(quality_group)
        self.dynamic_format_container.pack(fill=tk.X, pady=(5, 0))
        self.hdr_meta_frame = ttk.LabelFrame(self.dynamic_format_container,
                                             text="HDR10 Mastering Metadata (ST 2086 + CEA-861.3)",
                                             padding=5)
        meta_row1 = ttk.Frame(self.hdr_meta_frame)
        meta_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(meta_row1, text="Master Display:").pack(side=tk.LEFT, padx=(0, 5))
        self.hdr_master_display_entry = ttk.Entry(meta_row1, textvariable=self.hdr_master_display_var)
        self.hdr_master_display_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        ToolTip(self.hdr_master_display_entry,
                "Format: G(x,y)B(x,y)R(x,y)WP(x,y)L(max,min). Default = Sony BVM-X300 (YouTube fallback).")
        meta_row2 = ttk.Frame(self.hdr_meta_frame)
        meta_row2.pack(fill=tk.X)
        ttk.Label(meta_row2, text="MaxCLL, MaxFALL:").pack(side=tk.LEFT, padx=(0, 5))
        self.hdr_max_cll_entry = ttk.Entry(meta_row2, textvariable=self.hdr_max_cll_var, width=14)
        self.hdr_max_cll_entry.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(meta_row2, text="Reset to YouTube Defaults",
                   command=self._reset_hdr_metadata_defaults).pack(side=tk.LEFT)
        meta_row3 = ttk.Frame(self.hdr_meta_frame)
        meta_row3.pack(fill=tk.X, pady=(5, 0))
        self.hdr_embed_lut_cb = ttk.Checkbutton(
            meta_row3, text="Embed .cube LUT in MKV (YouTube HDR)",
            variable=self.hdr_embed_lut_var,
            command=self._sync_hdr_embed_lut_ui)
        self.hdr_embed_lut_cb.pack(side=tk.LEFT, padx=(0, 5))
        self.hdr_lut_entry = ttk.Entry(meta_row3, textvariable=self.hdr_lut_file_var)
        self.hdr_lut_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.hdr_lut_browse_btn = ttk.Button(meta_row3, text="...", command=self.browse_hdr_lut_file, width=4)
        self.hdr_lut_browse_btn.pack(side=tk.LEFT)
        ToolTip(self.hdr_embed_lut_cb,
                "Embeds a 3D .cube LUT file as an application/x-cube Matroska attachment inside the output .mkv.\n"
                "YouTube uses this embedded LUT to generate a high-quality custom SDR conversion.")

        self.hdr2sdr_frame = ttk.LabelFrame(self.dynamic_format_container,
                                            text="HDR to SDR Conversion (3D LUT)",
                                            padding=5)
        lut_row1 = ttk.Frame(self.hdr2sdr_frame)
        lut_row1.pack(fill=tk.X)
        self.hdr_to_sdr_lut_cb = ttk.Checkbutton(
            lut_row1, text="Convert HDR input to SDR using .cube LUT",
            variable=self.hdr_to_sdr_lut_var,
            command=self._sync_hdr_to_sdr_lut_ui)
        self.hdr_to_sdr_lut_cb.pack(side=tk.LEFT, padx=(0, 5))
        self.lut_entry = ttk.Entry(lut_row1, textvariable=self.lut_file_var)
        self.lut_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.lut_browse_btn = ttk.Button(lut_row1, text="...", command=self.browse_lut_file, width=4)
        self.lut_browse_btn.pack(side=tk.LEFT, padx=(0, 2))
        self.lut_reset_btn = ttk.Button(lut_row1, text="Reset", command=self._reset_sdr_lut_default)
        self.lut_reset_btn.pack(side=tk.LEFT)
        ToolTip(self.hdr_to_sdr_lut_cb,
                "When input video is HDR (PQ/HLG) and output format is SDR, applies this 3D LUT\n"
                "with tetrahedral interpolation to convert HDR colors into SDR BT.709.\n"
                "Automatically bypassed if input is already SDR.")
        self.hdr2sdr_frame.pack_forget()

        self.dovi_frame = ttk.LabelFrame(
            self.dynamic_format_container,
            text="Dolby Vision (RPU auto-generated from source)",
            padding=5)
        dov_row = ttk.Frame(self.dovi_frame)
        dov_row.pack(fill=tk.X)
        ttk.Label(dov_row, text="Mastering Display:").pack(side=tk.LEFT, padx=(0, 5))
        self.dovi_mastering_combo = ttk.Combobox(
            dov_row, textvariable=self.dovi_mastering_id_var,
            state="readonly", width=44)
        self.dovi_mastering_combo.pack(side=tk.LEFT, padx=5)
        self.dovi_mastering_combo.bind(
            "<<ComboboxSelected>>", self._on_dovi_mastering_selected)
        ttk.Checkbutton(dov_row, text="Keep XML",
                        variable=self.dovi_keep_xml_var).pack(side=tk.LEFT, padx=(15, 0))
        self.dovi_frame.pack_forget()
        self.sdr2hdr_frame = ttk.LabelFrame(
            self.dynamic_format_container, text="SDR to HDR (NVENC AI TrueHDR)", padding=5)
        s2h_row = ttk.Frame(self.sdr2hdr_frame)
        s2h_row.pack(fill=tk.X)
        self.sdr_to_hdr_cb = ttk.Checkbutton(
            s2h_row, text="Convert SDR to HDR (PQ only)",
            variable=self.sdr_to_hdr_var,
            command=self._on_sdr_to_hdr_toggle)
        self.sdr_to_hdr_cb.pack(side=tk.LEFT, padx=(0, 15))
        ttk.Label(s2h_row, text="Pipeline:").pack(side=tk.LEFT, padx=(0, 2))
        self.sdr_to_hdr_pipeline_combo = ttk.Combobox(
            s2h_row, textvariable=self.truehdr_pipeline_var,
            values=["auto", "1-pass", "2-pass"], state="readonly", width=8)
        self.sdr_to_hdr_pipeline_combo.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(self.sdr_to_hdr_pipeline_combo,
                "auto: 1-Pass for 1:1 res, 2-Pass for upscales.\n"
                "1-pass: Force inline (fastest, dim subtitles).\n"
                "2-pass: Force preprocessor (slowest, bright subtitles).")
        ttk.Label(s2h_row, text="Working resolution:").pack(side=tk.LEFT, padx=(0, 5))
        self.sdr_to_hdr_res_combo = ttk.Combobox(
            s2h_row, textvariable=self.sdr_to_hdr_res_var,
            values=["source", "1080p"], state="readonly", width=10)
        self.sdr_to_hdr_res_combo.pack(side=tk.LEFT)
        self.sdr_to_hdr_all_intra_cb = ttk.Checkbutton(
            s2h_row, text="All-Intra (All-I)",
            variable=self.nvenc_intermediate_all_i_var)
        self.sdr_to_hdr_all_intra_cb.pack(side=tk.LEFT, padx=(10, 0))
        ToolTip(self.sdr_to_hdr_all_intra_cb,
                "Encode intermediate prepasses (TrueHDR / SuperRes) using All-Intra frames (GOP 1).\n"
                "Provides zero temporal compression artifacts and instant downstream seeking.\n"
                "Default: ON.")
        s2h_row2 = ttk.Frame(self.sdr2hdr_frame)
        s2h_row2.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(s2h_row2, text="Contrast:").pack(side=tk.LEFT, padx=(0, 2))
        self.sdr_to_hdr_contrast_entry = ttk.Entry(
            s2h_row2, textvariable=self.truehdr_contrast_var, width=5)
        self.sdr_to_hdr_contrast_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(self.sdr_to_hdr_contrast_entry, "TrueHDR Contrast adjustment (default: 100).")
        ttk.Label(s2h_row2, text="Saturation:").pack(side=tk.LEFT, padx=(0, 2))
        self.sdr_to_hdr_saturation_entry = ttk.Entry(
            s2h_row2, textvariable=self.truehdr_saturation_var, width=5)
        self.sdr_to_hdr_saturation_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(self.sdr_to_hdr_saturation_entry, "TrueHDR Saturation adjustment (default: 100).")
        ttk.Label(s2h_row2, text="Middle Gray:").pack(side=tk.LEFT, padx=(0, 2))
        self.sdr_to_hdr_middlegray_entry = ttk.Entry(
            s2h_row2, textvariable=self.truehdr_middlegray_var, width=5)
        self.sdr_to_hdr_middlegray_entry.pack(side=tk.LEFT)
        ToolTip(self.sdr_to_hdr_middlegray_entry, "TrueHDR Middle Gray level (default: 44, lower = darker mid-tones).")
        self.sdr_to_hdr_subtitle_warn_lbl = ttk.Label(
            self.sdr2hdr_frame,
            text="⚠️ Warning: 1-Pass mode keeps burned subtitles dim in HDR.",
            foreground="#B8860B"
        )
        self.sdr_to_hdr_subtitle_warn_lbl.pack(fill=tk.X, pady=(2, 0))
        self.sdr_to_hdr_subtitle_warn_lbl.pack_forget()
        ToolTip(self.sdr2hdr_frame,
                "Uses NVIDIA RTX TrueHDR to upconvert SDR content to HDR10 PQ.\n"
                "Requires an NVEncC backend. HLG output is not supported for SDR sources.\n"
                "1080p working resolution runs TrueHDR at 1080p then upscales.")
        self.sdr2hdr_frame.pack_forget()
        constraints_group = ttk.LabelFrame(quality_group, text="Target & Constraints", padding=5)
        constraints_group.pack(fill=tk.X, pady=(5, 0))
        con_row1 = ttk.Frame(constraints_group)
        con_row1.pack(fill=tk.X)
        ttk.Checkbutton(con_row1, text="Manual Bitrate", variable=self.override_bitrate_var,
                        command=self._toggle_bitrate_override).pack(side=tk.LEFT)
        self.manual_bitrate_entry = ttk.Entry(con_row1, textvariable=self.manual_bitrate_var,
                                              width=8, state="disabled")
        self.manual_bitrate_entry.pack(side=tk.LEFT, padx=5)
        ttk.Label(con_row1, text="kbps").pack(side=tk.LEFT)
        ttk.Label(con_row1, text="Max Size:").pack(side=tk.LEFT, padx=(20, 5))
        self.max_size_entry = ttk.Entry(con_row1, textvariable=self.max_size_mb_var, width=6)
        self.max_size_entry.pack(side=tk.LEFT)
        ttk.Label(con_row1, text="MB").pack(side=tk.LEFT, padx=(2, 0))
        ttk.Label(con_row1, text="Max Dur:").pack(side=tk.LEFT, padx=(20, 5))
        self.max_dur_entry = ttk.Entry(con_row1, textvariable=self.max_duration_var, width=6)
        self.max_dur_entry.pack(side=tk.LEFT)
        ttk.Label(con_row1, text="s").pack(side=tk.LEFT, padx=(2, 0))
        con_row2 = ttk.Frame(constraints_group)
        con_row2.pack(fill=tk.X, pady=(5, 0))
        self.add_blank_end_cb = ttk.Checkbutton(
            con_row2, text="Add Blank Video at End", variable=self.add_blank_end_var,
            command=lambda: [self._toggle_blank_end_options(),
                             self._update_selected_jobs("add_blank_end")])
        self.add_blank_end_cb.pack(side=tk.LEFT)
        ttk.Label(con_row2, text="Duration:").pack(side=tk.LEFT, padx=(10, 5))
        self.blank_end_dur_entry = ttk.Entry(con_row2, textvariable=self.blank_end_duration_var, width=6)
        self.blank_end_dur_entry.pack(side=tk.LEFT)
        ttk.Label(con_row2, text="s").pack(side=tk.LEFT, padx=(2, 0))
        ToolTip(self.add_blank_end_cb, "Appends a blank black video screen with silent audio at the end of the video.")
        self._toggle_blank_end_options()
        fruc_frame = ttk.Frame(quality_group)
        fruc_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Checkbutton(fruc_frame, text="Enable FRUC", variable=self.fruc_var,
                        command=lambda: [self.toggle_fruc_fps(),
                                         self._update_selected_jobs("fruc")]).pack(side=tk.LEFT)
        ttk.Label(fruc_frame, text="FRUC FPS:").pack(side=tk.LEFT, padx=(5, 5))
        self.fruc_fps_entry = ttk.Entry(fruc_frame, textvariable=self.fruc_fps_var, width=5, state="disabled")
        self.fruc_fps_entry.pack(side=tk.LEFT)
        sharpen_group = ttk.LabelFrame(quality_group, text="Sharpening", padding=10)
        sharpen_group.pack(fill=tk.X, pady=(5, 0))
        ttk.Checkbutton(sharpen_group, text="Enable Sharpening", variable=self.use_sharpening_var,
                        command=lambda: self._update_selected_jobs("use_sharpening")).pack(side=tk.LEFT)
        ttk.Label(sharpen_group, text="Algo:").pack(side=tk.LEFT, padx=(10, 5))
        self.sharpen_algo_combo = ttk.Combobox(sharpen_group, textvariable=self.sharpening_algo_var,
                                               values=["cas", "unsharp"], width=8, state="readonly")
        self.sharpen_algo_combo.pack(side=tk.LEFT)
        self.sharpen_algo_combo.bind("<<ComboboxSelected>>",
                                     lambda e: self._update_selected_jobs("sharpening_algo"))
        ttk.Label(sharpen_group, text="Strength:").pack(side=tk.LEFT, padx=(10, 5))
        self.sharpen_strength_entry = ttk.Entry(sharpen_group,
                                                textvariable=self.sharpening_strength_var, width=5)
        self.sharpen_strength_entry.pack(side=tk.LEFT)
        self._toggle_upscale_options()
        self._update_hybrid_block_states()
        self._update_composite_offset_labels()
        self._update_video_offset_labels()

    def _reset_hdr_metadata_defaults(self):
        self.hdr_master_display_var.set(DEFAULT_HDR_MASTER_DISPLAY)
        self.hdr_max_cll_var.set(DEFAULT_HDR_MAX_CLL)
        self.hdr_embed_lut_var.set(DEFAULT_HDR_EMBED_LUT)
        self.hdr_lut_file_var.set(DEFAULT_HDR_LUT_PATH)
        self._sync_hdr_embed_lut_ui()

    def _reset_sdr_lut_default(self):
        self.lut_file_var.set(DEFAULT_LUT_PATH)
        self.hdr_to_sdr_lut_var.set(DEFAULT_HDR_TO_SDR_LUT)
        self._sync_hdr_to_sdr_lut_ui()
        self._update_selected_jobs("lut_file", "hdr_to_sdr_lut")

    def _sync_hdr_embed_lut_ui(self):
        st = "normal" if self.hdr_embed_lut_var.get() else "disabled"
        if hasattr(self, "hdr_lut_entry"):
            self.hdr_lut_entry.config(state=st)
        if hasattr(self, "hdr_lut_browse_btn"):
            self.hdr_lut_browse_btn.config(state=st)
        self._update_selected_jobs("hdr_embed_lut")

    def _sync_hdr_to_sdr_lut_ui(self):
        st = "normal" if self.hdr_to_sdr_lut_var.get() else "disabled"
        if hasattr(self, "lut_entry"):
            self.lut_entry.config(state=st)
        if hasattr(self, "lut_browse_btn"):
            self.lut_browse_btn.config(state=st)
        self._update_selected_jobs("hdr_to_sdr_lut")

    def browse_hdr_lut_file(self):
        file_path = filedialog.askopenfilename(title="Select HDR .cube LUT File",
                                               filetypes=[("3D LUT files", "*.cube"),
                                                          ("All files", "*.*")])
        if file_path:
            self.hdr_lut_file_var.set(file_path)
            self._update_selected_jobs("hdr_lut_file")

    # =========================================================================
    # === v8.25: Loudness tab with per-track scope ===
    # =========================================================================
    def setup_loudness_tab(self, parent):
        # === Apply-to scope group ===
        scope_group = ttk.LabelFrame(parent, text="Apply Loudness Processing To", padding=10)
        scope_group.pack(fill=tk.X, pady=(0, 5))

        ttk.Checkbutton(scope_group, text="Mono tracks",
                        variable=self.loudness_apply_mono_var,
                        command=lambda: self._update_selected_jobs("loudness_apply_mono")
                        ).pack(anchor="w")
        ttk.Checkbutton(scope_group, text="Stereo tracks (Standard Downmix + Sofalizer)",
                        variable=self.loudness_apply_stereo_var,
                        command=lambda: self._update_selected_jobs("loudness_apply_stereo")
                        ).pack(anchor="w")
        ttk.Checkbutton(scope_group, text="5.1 Surround bed",
                        variable=self.loudness_apply_surround_51_var,
                        command=lambda: self._update_selected_jobs("loudness_apply_surround_51")
                        ).pack(anchor="w")
        ttk.Checkbutton(scope_group, text="Eclipsa / IAMF streams",
                        variable=self.loudness_apply_eclipsa_var,
                        command=lambda: self._update_selected_jobs("loudness_apply_eclipsa")
                        ).pack(anchor="w")
        ToolTip(scope_group,
                "Choose which output tracks receive the loudness chain "
                "(Compression & Limiting, Dynamic Normalization, EBU R128).\n"
                "Unchecked track types pass through unaffected.\n"
                "Useful for normalizing only the stereo downmix while preserving "
                "the surround bed's original dynamics.")

        loudness_group = ttk.LabelFrame(parent, text="Loudness & Normalization", padding=10)
        loudness_group.pack(fill=tk.X, pady=(0, 5))
        self.loudness_war_checkbox = ttk.Checkbutton(
            loudness_group,
            text="Enable Compression & Limiting (acompressor + alimiter)",
            variable=self.use_loudness_war_var,
            command=self._toggle_audio_norm_options)
        self.loudness_war_checkbox.pack(anchor="w")
        self.lw_frame = ttk.Frame(loudness_group)
        self.lw_frame.pack(fill=tk.X, padx=(20, 0), pady=(2, 8))
        self.lw_frame.columnconfigure(1, weight=1)
        self.lw_frame.columnconfigure(3, weight=1)
        self.lw_frame.columnconfigure(5, weight=1)
        ttk.Label(self.lw_frame, text="Threshold (dB):").grid(row=0, column=0, sticky="w", pady=2)
        self.comp_threshold_entry = ttk.Entry(self.lw_frame, textvariable=self.comp_threshold_var, width=8)
        self.comp_threshold_entry.grid(row=0, column=1, sticky="w", padx=5)
        ttk.Label(self.lw_frame, text="Ratio:").grid(row=0, column=2, sticky="w", pady=2, padx=(10, 0))
        self.comp_ratio_entry = ttk.Entry(self.lw_frame, textvariable=self.comp_ratio_var, width=8)
        self.comp_ratio_entry.grid(row=0, column=3, sticky="w", padx=5)
        ttk.Label(self.lw_frame, text="Makeup Gain (dB):").grid(row=0, column=4, sticky="w", pady=2,
                                                                 padx=(10, 0))
        self.comp_makeup_entry = ttk.Entry(self.lw_frame, textvariable=self.comp_makeup_var, width=8)
        self.comp_makeup_entry.grid(row=0, column=5, sticky="w", padx=5)
        ttk.Label(self.lw_frame, text="Attack (ms):").grid(row=1, column=0, sticky="w", pady=2)
        self.comp_attack_entry = ttk.Entry(self.lw_frame, textvariable=self.comp_attack_var, width=8)
        self.comp_attack_entry.grid(row=1, column=1, sticky="w", padx=5)
        ttk.Label(self.lw_frame, text="Release (ms):").grid(row=1, column=2, sticky="w", pady=2, padx=(10, 0))
        self.comp_release_entry = ttk.Entry(self.lw_frame, textvariable=self.comp_release_var, width=8)
        self.comp_release_entry.grid(row=1, column=3, sticky="w", padx=5)
        ttk.Label(self.lw_frame, text="Limit Peak (dB):").grid(row=1, column=4, sticky="w", pady=2,
                                                                padx=(10, 0))
        self.limit_limit_entry = ttk.Entry(self.lw_frame, textvariable=self.limit_limit_var, width=8)
        self.limit_limit_entry.grid(row=1, column=5, sticky="w", padx=5)
        self.dyn_norm_checkbox = ttk.Checkbutton(loudness_group, text="Dynamic Normalization (dynaudnorm)",
                                                 variable=self.use_dynaudnorm_var,
                                                 command=self._toggle_audio_norm_options)
        self.dyn_norm_checkbox.pack(anchor="w", pady=(5, 0))
        self.dyn_norm_frame = ttk.Frame(loudness_group)
        self.dyn_norm_frame.pack(fill=tk.X, padx=(20, 0), pady=(2, 8))
        self.dyn_norm_frame.columnconfigure(1, weight=1)
        ttk.Label(self.dyn_norm_frame, text="Frame Len (ms):").grid(row=0, column=0, sticky="w", pady=2)
        self.dyn_frame_len_entry = ttk.Entry(self.dyn_norm_frame,
                                             textvariable=self.dyn_frame_len_var, width=8)
        self.dyn_frame_len_entry.grid(row=0, column=1, sticky="w", padx=5)
        ttk.Label(self.dyn_norm_frame, text="Filter Window:").grid(row=0, column=2, sticky="w",
                                                                    pady=2, padx=(10, 0))
        self.dyn_gauss_win_entry = ttk.Entry(self.dyn_norm_frame,
                                             textvariable=self.dyn_gauss_win_var, width=8)
        self.dyn_gauss_win_entry.grid(row=0, column=3, sticky="w", padx=5)
        ttk.Label(self.dyn_norm_frame, text="Target Peak:").grid(row=1, column=0, sticky="w", pady=2)
        self.dyn_peak_entry = ttk.Entry(self.dyn_norm_frame, textvariable=self.dyn_peak_var, width=8)
        self.dyn_peak_entry.grid(row=1, column=1, sticky="w", padx=5)
        ttk.Label(self.dyn_norm_frame, text="Max Gain:").grid(row=1, column=2, sticky="w", pady=2, padx=(10, 0))
        self.dyn_max_gain_entry = ttk.Entry(self.dyn_norm_frame,
                                            textvariable=self.dyn_max_gain_var, width=8)
        self.dyn_max_gain_entry.grid(row=1, column=3, sticky="w", padx=5)
        self.audio_norm_checkbox = ttk.Checkbutton(loudness_group, text="EBU R128 Normalization (loudnorm)",
                                                   variable=self.normalize_audio_var,
                                                   command=self._toggle_audio_norm_options)
        self.audio_norm_checkbox.pack(anchor="w", pady=(5, 0))
        self.audio_norm_frame = ttk.Frame(loudness_group)
        self.audio_norm_frame.pack(fill=tk.X, padx=(20, 0), pady=(2, 8))
        self.audio_norm_frame.columnconfigure(1, weight=1)
        ttk.Label(self.audio_norm_frame, text="Loudness Target (LUFS):").grid(row=0, column=0,
                                                                              sticky="w", pady=2)
        self.loudness_target_entry = ttk.Entry(self.audio_norm_frame,
                                               textvariable=self.loudness_target_var, width=8)
        self.loudness_target_entry.grid(row=0, column=1, sticky="w", padx=5)
        ttk.Label(self.audio_norm_frame, text="Loudness Range (LRA):").grid(row=0, column=2, sticky="w",
                                                                            pady=2, padx=(10, 0))
        self.loudness_range_entry = ttk.Entry(self.audio_norm_frame,
                                              textvariable=self.loudness_range_var, width=8)
        self.loudness_range_entry.grid(row=0, column=3, sticky="w", padx=5)
        ttk.Label(self.audio_norm_frame, text="True Peak (dBTP):").grid(row=1, column=0, sticky="w", pady=2)
        self.true_peak_entry = ttk.Entry(self.audio_norm_frame,
                                         textvariable=self.true_peak_var, width=8)
        self.true_peak_entry.grid(row=1, column=1, sticky="w", padx=5)
        self.measure_loudness_checkbox = ttk.Checkbutton(
            loudness_group,
            text="Measure Output Loudness (Save JSON metadata)",
            variable=self.measure_loudness_var,
            command=lambda: self._update_selected_jobs("measure_loudness"))
        self.measure_loudness_checkbox.pack(anchor="w", pady=(5, 0))

    # =========================================================================
    # === v8.24: Audio tab with delivery target + 15-speaker grid ===
    # =========================================================================
    def setup_audio_tab(self, parent):
        self.audio_notice_frame = ttk.Frame(parent)
        self.audio_notice_frame.pack(fill=tk.X, pady=(0, 8))
        self.audio_notice_label = ttk.Label(self.audio_notice_frame, text="", foreground="#c0392b",
                                            font=("Arial", 9, "bold"), wraplength=650, justify=tk.LEFT)
        self.audio_notice_label.pack(fill=tk.X, padx=5, pady=2)
        self.audio_notice_frame.pack_forget()

        delivery_group = ttk.LabelFrame(parent, text="Delivery Target", padding=10)
        delivery_group.pack(fill=tk.X, pady=(0, 8))
        delivery_row = ttk.Frame(delivery_group)
        delivery_row.pack(fill=tk.X)
        ttk.Label(delivery_row, text="Target:").pack(side=tk.LEFT, padx=(0, 5))
        self.delivery_target_combo = ttk.Combobox(
            delivery_row,
            textvariable=self.audio_delivery_target_var,
            values=DELIVERY_TARGET_LABELS,
            state="readonly",
            width=32)
        self.delivery_target_combo.pack(side=tk.LEFT)
        ToolTip(self.delivery_target_combo,
                "Custom = the manual track checkboxes below.\n"
                "YouTube targets adapt to the source channel count.\n"
                "Archival copies the source audio bitstream verbatim.")
        self.delivery_hint_label = ttk.Label(
            delivery_group, text="", foreground="#555555",
            font=("Arial", 9, "italic"), wraplength=650, justify=tk.LEFT)
        self.delivery_hint_label.pack(anchor="w", pady=(4, 0))

        tracks_group = ttk.LabelFrame(parent, text="Output Audio Tracks", padding=10)
        tracks_group.pack(fill=tk.X, pady=5)
        self.audio_cb_mono = ttk.Checkbutton(tracks_group, text="Mono (Downmix)",
                                             variable=self.audio_mono_var,
                                             command=self._update_audio_options_ui)
        self.audio_cb_mono.pack(anchor="w")
        self.audio_cb_stereo = ttk.Checkbutton(tracks_group, text="Stereo (Standard Downmix)",
                                               variable=self.audio_stereo_downmix_var,
                                               command=self._update_audio_options_ui)
        self.audio_cb_stereo.pack(anchor="w")
        self.audio_cb_sofa = ttk.Checkbutton(tracks_group, text="Stereo (Sofalizer for Headphones)",
                                             variable=self.audio_stereo_sofalizer_var,
                                             command=self._update_audio_options_ui)
        self.audio_cb_sofa.pack(anchor="w")
        sofa_frame = ttk.Frame(tracks_group)
        sofa_frame.pack(fill=tk.X, padx=(20, 0))
        ttk.Label(sofa_frame, text="SOFA File:").pack(side=tk.LEFT)
        self.sofa_entry = ttk.Entry(sofa_frame, textvariable=self.sofa_file_var)
        self.sofa_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.sofa_browse_btn = ttk.Button(sofa_frame, text="...", command=self.browse_sofa_file, width=4)
        self.sofa_browse_btn.pack(side=tk.LEFT)

        sofa_opts_frame = ttk.Frame(tracks_group)
        sofa_opts_frame.pack(fill=tk.X, padx=(20, 0), pady=(2, 2))
        ttk.Label(sofa_opts_frame, text="Gain (dB):").pack(side=tk.LEFT)
        self.sofa_gain_entry = ttk.Entry(sofa_opts_frame, textvariable=self.sofa_gain_var, width=5)
        self.sofa_gain_entry.pack(side=tk.LEFT, padx=(5, 15))
        ToolTip(self.sofa_gain_entry,
                "Pre-gain applied in sofalizer (dB, from -20 to 40).\n"
                "When 'Normalize SOFA IRs' is enabled, negative gain (e.g. -6.0)\n"
                "or enabling 'Limit Output (alimiter)' prevents multi-channel clipping.")
        self.sofa_norm_cb = ttk.Checkbutton(
            sofa_opts_frame, text="Normalize SOFA IRs", variable=self.sofa_normalize_var)
        self.sofa_norm_cb.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(self.sofa_norm_cb,
                "Normalizes the HRIR impulse responses inside the .sofa file (sofalizer normalize=1).\n"
                "Note: This boosts IR gain (~8 dB) rather than peak-limiting the output audio,\n"
                "so summed surround channels can exceed 0 dBFS unless 'Limit Output' is enabled.")
        self.sofa_limiter_cb = ttk.Checkbutton(
            sofa_opts_frame, text="Limit Output (alimiter)",
            variable=self.sofa_limiter_var, command=self._update_audio_options_ui)
        self.sofa_limiter_cb.pack(side=tk.LEFT, padx=(0, 8))
        ToolTip(self.sofa_limiter_cb,
                "Chains a lookahead limiter (alimiter=limit=<X>dB:level=false:asc=true)\n"
                "immediately after sofalizer to catch 32-bit float multi-channel sums\n"
                "exceeding 0 dBFS before downstream filters or AAC encoding.")
        ttk.Label(sofa_opts_frame, text="Limit (dB):").pack(side=tk.LEFT)
        self.sofa_limiter_limit_entry = ttk.Entry(
            sofa_opts_frame, textvariable=self.sofa_limiter_limit_var, width=5)
        self.sofa_limiter_limit_entry.pack(side=tk.LEFT, padx=(5, 0))
        ToolTip(self.sofa_limiter_limit_entry,
                "True ceiling in dBFS (e.g. -0.5 or -1.0) for the post-sofalizer limiter.\n"
                "Uses level=false so the output is not auto-boosted back to 0 dBFS.")

        sofa_speakers_outer = ttk.LabelFrame(tracks_group, text="Speaker Directions (HRTF Angles)")
        sofa_speakers_outer.pack(fill=tk.X, padx=(20, 0), pady=(2, 4))
        spk_grid = ttk.Frame(sofa_speakers_outer)
        spk_grid.pack(padx=5, pady=5)
        for c in range(6):
            spk_grid.columnconfigure(c, weight=1)
        entry_w = 5
        self.sofa_spk_entries = {}

        def _make_spk(parent, row, col, label, var, sticky="w"):
            f = ttk.Frame(parent)
            f.grid(row=row, column=col, padx=3, pady=1, sticky=sticky)
            ttk.Label(f, text=label, width=4).pack(side=tk.LEFT)
            e = ttk.Entry(f, textvariable=var, width=entry_w, justify="center")
            e.pack(side=tk.LEFT)
            self.sofa_spk_entries[label] = e
            return e

        _make_spk(spk_grid, 0, 0, "FL",  self.sofa_spk_vars["FL"],  "w")
        _make_spk(spk_grid, 0, 2, "FC",  self.sofa_spk_vars["FC"],  "ew")
        _make_spk(spk_grid, 0, 4, "FR",  self.sofa_spk_vars["FR"],  "e")
        _make_spk(spk_grid, 1, 0, "SL",  self.sofa_spk_vars["SL"],  "w")
        ttk.Label(spk_grid, text="\U0001F3A7",
                  font=("Segoe UI Emoji", 14)).grid(row=1, column=2, padx=3, pady=1)
        _make_spk(spk_grid, 1, 4, "SR",  self.sofa_spk_vars["SR"],  "e")
        _make_spk(spk_grid, 2, 0, "BL",  self.sofa_spk_vars["BL"],  "w")
        _make_spk(spk_grid, 2, 2, "BC",  self.sofa_spk_vars["BC"],  "ew")
        _make_spk(spk_grid, 2, 4, "BR",  self.sofa_spk_vars["BR"],  "e")
        _make_spk(spk_grid, 3, 0, "LFE", self.sofa_spk_vars["LFE"], "w")
        _make_spk(spk_grid, 4, 0, "TFL", self.sofa_spk_vars["TFL"], "w")
        _make_spk(spk_grid, 4, 2, "TFC", self.sofa_spk_vars["TFC"], "ew")
        _make_spk(spk_grid, 4, 4, "TFR", self.sofa_spk_vars["TFR"], "e")
        _make_spk(spk_grid, 5, 0, "TBL", self.sofa_spk_vars["TBL"], "w")
        _make_spk(spk_grid, 5, 2, "TBC", self.sofa_spk_vars["TBC"], "ew")
        _make_spk(spk_grid, 5, 4, "TBR", self.sofa_spk_vars["TBR"], "e")

        self.audio_cb_surround = ttk.Checkbutton(tracks_group, text="5.1 Surround",
                                                 variable=self.audio_surround_51_var,
                                                 command=self._update_audio_options_ui)
        self.audio_cb_surround.pack(anchor="w", pady=(5, 0))
        ttk.Separator(tracks_group, orient='horizontal').pack(fill='x', pady=10)
        self.audio_cb_passthrough = ttk.Checkbutton(tracks_group, text="Passthrough (Copy Original Audio)",
                                                    variable=self.audio_passthrough_var,
                                                    command=self._update_audio_options_ui)
        self.audio_cb_passthrough.pack(anchor="w")

    def setup_title_tab(self, parent):
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill=tk.X, pady=(0, 10))
        self.title_burn_cb = ttk.Checkbutton(action_frame, text="Enable Title Burning",
                                             variable=self.title_burn_var,
                                             command=lambda: self._update_selected_jobs("title_burn_enabled"))
        self.title_burn_cb.pack(side=tk.LEFT)
        source_group = ttk.LabelFrame(parent, text="Title Source", padding=10)
        source_group.pack(fill=tk.X, pady=5)
        suffix_frame = ttk.Frame(source_group)
        suffix_frame.pack(fill=tk.X, pady=2)
        ttk.Label(suffix_frame, text="JSON Suffix:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(suffix_frame, textvariable=self.title_json_suffix_var, width=15).pack(side=tk.LEFT)
        ttk.Label(suffix_frame, text="(e.g., -yt, -instagram, -tiktok)").pack(side=tk.LEFT, padx=(10, 0))
        sanitize_frame = ttk.Frame(source_group)
        sanitize_frame.pack(fill=tk.X, pady=2)
        ttk.Checkbutton(sanitize_frame, text="Remove hashtags from extracted title",
                        variable=self.title_remove_hashtags_var,
                        command=lambda: self._update_selected_jobs("title_remove_hashtags")).pack(side=tk.LEFT)
        ttk.Checkbutton(sanitize_frame, text="Enable emoji in title",
                        variable=self.title_enable_emoji_var,
                        command=lambda: self._update_selected_jobs("title_enable_emoji")
                        ).pack(side=tk.LEFT, padx=(15, 0))
        ttk.Checkbutton(sanitize_frame, text="Auto-detect title from JSON",
                        variable=self.title_autodetect_var,
                        command=self._on_title_autodetect_toggle).pack(side=tk.LEFT, padx=(15, 0))
        override_frame = ttk.Frame(source_group)
        override_frame.pack(fill=tk.X, pady=2)
        ttk.Label(override_frame, text="Title:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(override_frame, textvariable=self.title_override_var, width=50).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(override_frame, text="Detect",
                   command=lambda: self.detect_title_for_selected(force=True),
                   width=8).pack(side=tk.LEFT, padx=(5, 0))
        fallback_frame = ttk.Frame(source_group)
        fallback_frame.pack(fill=tk.X, pady=2)
        ttk.Label(fallback_frame, text="Fallback:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(fallback_frame, textvariable=self.title_fallback_var, width=50).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Label(fallback_frame, text="(used when no JSON title; saved with preset)").pack(
            side=tk.LEFT, padx=(5, 0))
        timing_group = ttk.LabelFrame(parent, text="Display Timing", padding=10)
        timing_group.pack(fill=tk.X, pady=5)
        timing_frame = ttk.Frame(timing_group)
        timing_frame.pack(fill=tk.X)
        ttk.Label(timing_frame, text="Start Time:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(timing_frame, textvariable=self.title_start_time_var, width=12).pack(side=tk.LEFT)
        ttk.Label(timing_frame, text="End Time:").pack(side=tk.LEFT, padx=(15, 5))
        ttk.Entry(timing_frame, textvariable=self.title_end_time_var, width=12).pack(side=tk.LEFT)
        ttk.Label(timing_frame, text="(Format: HH:MM:SS.cc)").pack(side=tk.LEFT, padx=(15, 0))
        main_style_group = ttk.LabelFrame(parent, text="Title Styling", padding=10)
        main_style_group.pack(fill=tk.BOTH, expand=True)
        general_style_frame = ttk.LabelFrame(main_style_group, text="General Style", padding=10)
        general_style_frame.pack(fill=tk.X, pady=5)

        pipeline_frame = ttk.Frame(general_style_frame)
        pipeline_frame.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(pipeline_frame, text="Pipeline:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(pipeline_frame, text="CPU (libass Live)",
                        variable=self.subtitle_pipeline_var, value="cpu_libass",
                        command=lambda: self._update_selected_jobs("subtitle_pipeline")).pack(side=tk.LEFT)
        ttk.Radiobutton(pipeline_frame, text="GPU (Direct CUDA)",
                        variable=self.subtitle_pipeline_var, value="gpu_cuda",
                        command=lambda: self._update_selected_jobs("subtitle_pipeline")).pack(side=tk.LEFT, padx=10)
        ttk.Label(pipeline_frame, text="(shared with Subtitles)").pack(side=tk.LEFT, padx=(0, 10))
        self.title_check_font_compatibility_cb = ttk.Checkbutton(
            pipeline_frame, text="Check Font Compatibility",
            variable=self.title_check_font_compatibility_var,
            command=lambda: self._update_selected_jobs("title_check_font_compatibility"))
        self.title_check_font_compatibility_cb.pack(side=tk.LEFT, padx=5)

        font_frame = ttk.Frame(general_style_frame)
        font_frame.pack(fill=tk.X, pady=2)
        font_row1 = ttk.Frame(font_frame)
        font_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(font_row1, text="Font:").pack(side=tk.LEFT, padx=(0, 19))
        self.title_font_combo = ttk.Combobox(font_row1, textvariable=self.title_font_var, width=25)
        self.title_font_combo.pack(side=tk.LEFT, padx=5)
        self.title_font_combo.bind("<<ComboboxSelected>>",
                                   lambda e: self._update_selected_jobs("title_font"))
        self.root.after(100, self._populate_title_fonts)
        ttk.Label(font_row1, text="Size:").pack(side=tk.LEFT, padx=(10, 5))
        ttk.Entry(font_row1, textvariable=self.title_font_size_var, width=5).pack(side=tk.LEFT)
        ttk.Label(font_row1, text="(1080p ref, auto-scales)").pack(side=tk.LEFT, padx=(6, 0))
        self.title_language_font_btn = ttk.Button(font_row1, text="Lang Overrides...", command=self.open_title_language_font_overrides_dialog)
        self.title_language_font_btn.pack(side=tk.LEFT, padx=(10, 0))

        font_row2 = ttk.Frame(font_frame)
        font_row2.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(font_row2, text="Kerning:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(font_row2, textvariable=self.title_spacing_var, width=4).pack(side=tk.LEFT)
        ttk.Label(font_row2, text="Line Spacing:").pack(side=tk.LEFT, padx=(15, 5))
        ttk.Entry(font_row2, textvariable=self.title_line_spacing_var, width=4).pack(side=tk.LEFT)

        style_frame = ttk.Frame(general_style_frame)
        style_frame.pack(fill=tk.X, pady=2)
        ttk.Checkbutton(style_frame, text="Bold", variable=self.title_bold_var,
                        command=lambda: self._update_selected_jobs("title_bold")).pack(side=tk.LEFT)
        ttk.Checkbutton(style_frame, text="Italic", variable=self.title_italic_var,
                        command=lambda: self._update_selected_jobs("title_italic")).pack(side=tk.LEFT, padx=15)
        ttk.Checkbutton(style_frame, text="Underline", variable=self.title_underline_var,
                        command=lambda: self._update_selected_jobs("title_underline")).pack(side=tk.LEFT)

        align_frame = ttk.Frame(general_style_frame)
        align_frame.pack(fill=tk.X, pady=2)
        align_row1 = ttk.Frame(align_frame)
        align_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(align_row1, text="Align:").pack(side=tk.LEFT, padx=(0, 15))
        ttk.Radiobutton(align_row1, text="Top", variable=self.title_alignment_var, value="top",
                        command=lambda: self._update_selected_jobs("title_alignment")).pack(side=tk.LEFT)
        ttk.Radiobutton(align_row1, text="Mid", variable=self.title_alignment_var, value="middle",
                        command=lambda: self._update_selected_jobs("title_alignment")).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(align_row1, text="Bot", variable=self.title_alignment_var, value="bottom",
                        command=lambda: self._update_selected_jobs("title_alignment")).pack(side=tk.LEFT)
        self.title_seam_align_rb = ttk.Radiobutton(align_row1, text="At Seam (Hybrid Only)",
                                                   variable=self.title_alignment_var, value="seam",
                                                   command=lambda: self._update_selected_jobs("title_alignment"))
        self.title_seam_align_rb.pack(side=tk.LEFT, padx=5)
        self.title_seam_align_rb.config(state="disabled")
        self.title_seam_h_lbl = ttk.Label(align_row1, text="H-Offset:")
        self.title_seam_h_lbl.pack(side=tk.LEFT, padx=(5, 2))
        self.title_seam_h_entry = ttk.Entry(align_row1,
                                            textvariable=self.title_seam_h_offset_var, width=5)
        self.title_seam_h_entry.pack(side=tk.LEFT)
        self.title_seam_v_lbl = ttk.Label(align_row1, text="V-Offset:")
        self.title_seam_v_lbl.pack(side=tk.LEFT, padx=(5, 2))
        self.title_seam_v_entry = ttk.Entry(align_row1,
                                            textvariable=self.title_seam_v_offset_var, width=5)
        self.title_seam_v_entry.pack(side=tk.LEFT)

        align_row2 = ttk.Frame(align_frame)
        align_row2.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(align_row2, text="Margins:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(align_row2, text="V-Margin:").pack(side=tk.LEFT, padx=(5, 2))
        ttk.Entry(align_row2, textvariable=self.title_margin_v_var, width=5).pack(side=tk.LEFT)
        ttk.Label(align_row2, text="L-Margin:").pack(side=tk.LEFT, padx=(10, 2))
        ttk.Entry(align_row2, textvariable=self.title_margin_l_var, width=5).pack(side=tk.LEFT)
        ttk.Label(align_row2, text="R-Margin:").pack(side=tk.LEFT, padx=(10, 2))
        ttk.Entry(align_row2, textvariable=self.title_margin_r_var, width=5).pack(side=tk.LEFT)

        reformat_frame = ttk.LabelFrame(main_style_group, text="Line Formatting", padding=10)
        reformat_frame.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(reformat_frame, text="Reformat to Single Wrapped Line",
                        variable=self.title_reformat_var,
                        command=lambda: self._update_selected_jobs("title_reformat")).pack(side=tk.LEFT)
        ttk.Checkbutton(reformat_frame, text="Keep title line breaks when wrapping",
                        variable=self.title_preserve_line_breaks_var,
                        command=lambda: self._update_selected_jobs("title_preserve_line_breaks")).pack(side=tk.LEFT, padx=(10, 0))
        ttk.Label(reformat_frame, text="Wrap at:").pack(side=tk.LEFT, padx=(10, 5))
        self.title_wrap_limit_entry = ttk.Entry(reformat_frame, textvariable=self.title_wrap_limit_var, width=5)
        self.title_wrap_limit_entry.pack(side=tk.LEFT)
        ttk.Label(reformat_frame, text="chars (0 = auto pixels)").pack(side=tk.LEFT, padx=(2, 0))
        ttk.Label(reformat_frame, text="Max lines:").pack(side=tk.LEFT, padx=(12, 5))
        ttk.Entry(reformat_frame, textvariable=self.title_max_lines_var, width=5).pack(side=tk.LEFT)
        ttk.Label(reformat_frame, text="(0 = unlimited)").pack(side=tk.LEFT, padx=(2, 0))

        fill_pane = CollapsiblePane(main_style_group, "Fill Properties", initial_state='expanded')
        fill_pane.pack(fill=tk.X, pady=2, padx=2)
        outline_pane = CollapsiblePane(main_style_group, "Outline Properties")
        outline_pane.pack(fill=tk.X, pady=2, padx=2)
        shadow_pane = CollapsiblePane(main_style_group, "Shadow Properties")
        shadow_pane.pack(fill=tk.X, pady=2, padx=2)

        fill_pane.container.columnconfigure(3, weight=1)
        ttk.Label(fill_pane.container, text="Color:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.title_fill_swatch = tk.Label(fill_pane.container, text="    ",
                                          bg=self.title_fill_color_var.get(), relief="sunken")
        self.title_fill_swatch.grid(row=0, column=1)
        ttk.Button(fill_pane.container, text="..",
                   command=lambda: self.choose_color(self.title_fill_color_var, self.title_fill_swatch,
                                                     "title_fill_color"), width=3).grid(row=0, column=2, padx=5)
        ttk.Label(fill_pane.container, text="Alpha:").grid(row=0, column=3, sticky="w", padx=(10, 5))
        ttk.Scale(fill_pane.container, from_=0, to=255, variable=self.title_fill_alpha_var,
                  orient=tk.HORIZONTAL,
                  command=lambda v: self._update_selected_jobs("title_fill_alpha")
                  ).grid(row=0, column=4, sticky="ew")

        outline_pane.container.columnconfigure(3, weight=1)
        ttk.Label(outline_pane.container, text="Color:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.title_outline_swatch = tk.Label(outline_pane.container, text="    ",
                                             bg=self.title_outline_color_var.get(), relief="sunken")
        self.title_outline_swatch.grid(row=0, column=1)
        ttk.Button(outline_pane.container, text="..",
                   command=lambda: self.choose_color(self.title_outline_color_var,
                                                     self.title_outline_swatch, "title_outline_color"),
                   width=3).grid(row=0, column=2, padx=5)
        ttk.Label(outline_pane.container, text="Alpha:").grid(row=0, column=3, sticky="w", padx=(10, 5))
        ttk.Scale(outline_pane.container, from_=0, to=255, variable=self.title_outline_alpha_var,
                  orient=tk.HORIZONTAL,
                  command=lambda v: self._update_selected_jobs("title_outline_alpha")
                  ).grid(row=0, column=4, sticky="ew")
        ttk.Label(outline_pane.container, text="Width:").grid(row=1, column=0, sticky="w", padx=(0, 5),
                                                               pady=(5, 0))
        ttk.Entry(outline_pane.container, textvariable=self.title_outline_width_var, width=5
                  ).grid(row=1, column=1, pady=(5, 0))

        shadow_pane.container.columnconfigure(3, weight=1)
        ttk.Label(shadow_pane.container, text="Color:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.title_shadow_swatch = tk.Label(shadow_pane.container, text="    ",
                                            bg=self.title_shadow_color_var.get(), relief="sunken")
        self.title_shadow_swatch.grid(row=0, column=1)
        ttk.Button(shadow_pane.container, text="..",
                   command=lambda: self.choose_color(self.title_shadow_color_var,
                                                     self.title_shadow_swatch, "title_shadow_color"),
                   width=3).grid(row=0, column=2, padx=5)
        title_shad_alpha_lbl = ttk.Label(shadow_pane.container, text="Alpha:")
        title_shad_alpha_lbl.grid(row=0, column=3, sticky="w", padx=(10, 5))
        ToolTip(title_shad_alpha_lbl, "Shadow Alpha: 0 = fully opaque (solid), 255 = fully transparent (invisible).")
        title_shad_scale = ttk.Scale(shadow_pane.container, from_=0, to=255, variable=self.title_shadow_alpha_var,
                  orient=tk.HORIZONTAL,
                  command=lambda v: self._update_selected_jobs("title_shadow_alpha")
                  )
        title_shad_scale.grid(row=0, column=4, sticky="ew")
        ToolTip(title_shad_scale, "Shadow Alpha: 0 = fully opaque (solid), 255 = fully transparent (invisible).")

        # Row 1: Mode & Offsets
        row1_frame = ttk.Frame(shadow_pane.container)
        row1_frame.grid(row=1, column=0, columnspan=5, sticky="w", pady=(5, 0))
        ttk.Label(row1_frame, text="Mode:").pack(side=tk.LEFT, padx=(0, 5))
        mode_cb = ttk.Combobox(row1_frame, textvariable=self.title_border_style_var,
                               values=["1 - Drop Shadow", "3 - Bounding Box"], width=17, state="readonly")
        mode_cb.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(mode_cb, "Border / Shadow Style: 1 = Outline with Drop Shadow, 3 = Opaque/Translucent Bounding Box around text.")
        ttk.Label(row1_frame, text="Offset X:").pack(side=tk.LEFT)
        ttk.Entry(row1_frame, textvariable=self.title_shadow_offset_x_var, width=5).pack(side=tk.LEFT, padx=(5, 10))
        ttk.Label(row1_frame, text="Y:").pack(side=tk.LEFT)
        ttk.Entry(row1_frame, textvariable=self.title_shadow_offset_y_var, width=5).pack(side=tk.LEFT, padx=(5, 0))

        # Row 2: Blur, Blur Mode, Spread, Blur Shadow Only
        row2_frame = ttk.Frame(shadow_pane.container)
        row2_frame.grid(row=2, column=0, columnspan=5, sticky="w", pady=(5, 0))
        ttk.Label(row2_frame, text="Blur:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(row2_frame, textvariable=self.title_shadow_blur_var, width=5).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(row2_frame, text="Type:").pack(side=tk.LEFT, padx=(0, 5))
        blur_mode_cb = ttk.Combobox(row2_frame, textvariable=self.title_shadow_blur_mode_var,
                                    values=["gaussian", "edge"], width=9, state="readonly")
        blur_mode_cb.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(blur_mode_cb, "Blur mode: gaussian = LibASS \\blur (smooth gaussian diffusion), edge = LibASS \\be (fast edge box blur).")
        ttk.Label(row2_frame, text="Spread:").pack(side=tk.LEFT, padx=(0, 5))
        title_spread_entry = ttk.Entry(row2_frame, textvariable=self.title_shadow_spread_var, width=5)
        title_spread_entry.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(title_spread_entry, "Shadow Spread: Expands (+) or contracts (-) the shadow silhouette size relative to text outline width.")
        ttk.Checkbutton(row2_frame, text="Blur Shadow Only", variable=self.title_shadow_blur_only_var,
                        command=lambda: self._update_selected_jobs("title_shadow_blur_only")
                        ).pack(side=tk.LEFT, padx=(5, 0))

        bg_pane = CollapsiblePane(main_style_group, "Background Properties")
        bg_pane.pack(fill=tk.X, pady=2, padx=2)
        bg_pane.container.columnconfigure(4, weight=1)
        ttk.Checkbutton(bg_pane.container, text="Enable Background Shape",
                        variable=self.title_bg_enabled_var,
                        command=lambda: self._update_selected_jobs("title_bg_enabled")
                        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=(0, 5), pady=(0, 5))
        mode_frame = ttk.Frame(bg_pane.container)
        mode_frame.grid(row=0, column=2, columnspan=3, sticky="w", padx=(10, 0), pady=(0, 5))
        ttk.Label(mode_frame, text="Mode:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(mode_frame, text="Per-Line Pill", variable=self.title_bg_mode_var, value="pill",
                        command=lambda: self._update_selected_jobs("title_bg_mode")
                        ).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(mode_frame, text="Single Box", variable=self.title_bg_mode_var, value="box",
                        command=lambda: self._update_selected_jobs("title_bg_mode")).pack(side=tk.LEFT)
        ttk.Label(bg_pane.container, text="Color:").grid(row=1, column=0, sticky="w", padx=(0, 5))
        self.title_bg_swatch = tk.Label(bg_pane.container, text="    ",
                                        bg=self.title_bg_color_var.get(), relief="sunken")
        self.title_bg_swatch.grid(row=1, column=1)
        ttk.Button(bg_pane.container, text="..",
                   command=lambda: self.choose_color(self.title_bg_color_var, self.title_bg_swatch,
                                                     "title_bg_color"), width=3).grid(row=1, column=2, padx=5)
        ttk.Label(bg_pane.container, text="Alpha:").grid(row=1, column=3, sticky="w", padx=(10, 5))
        ttk.Scale(bg_pane.container, from_=0, to=255, variable=self.title_bg_alpha_var,
                  orient=tk.HORIZONTAL,
                  command=lambda v: self._update_selected_jobs("title_bg_alpha")
                  ).grid(row=1, column=4, sticky="ew")
        dim_frame = ttk.Frame(bg_pane.container)
        dim_frame.grid(row=2, column=0, columnspan=5, sticky="w", pady=(5, 0))
        ttk.Label(dim_frame, text="Radius:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(dim_frame, textvariable=self.title_bg_radius_var, width=5).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(dim_frame, text="Pad X:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(dim_frame, textvariable=self.title_bg_pad_x_var, width=5).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(dim_frame, text="Pad Y:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(dim_frame, textvariable=self.title_bg_pad_y_var, width=5).pack(side=tk.LEFT)

        nvencc_title_pane = CollapsiblePane(main_style_group, "NVEncC GPU Subburn Modifiers (Direct CUDA) (shared)",
                                            initial_state='collapsed')
        nvencc_title_pane.pack(fill=tk.X, pady=2, padx=2)

        t_row0 = ttk.Frame(nvencc_title_pane.container)
        t_row0.pack(fill=tk.X, pady=2)
        ttk.Label(t_row0, text="Shaping:").pack(side=tk.LEFT, padx=(0, 5))
        t_shaping_combo = ttk.Combobox(t_row0, textvariable=self.nvencc_subburn_shaping_var,
                                     values=["complex", "simple"], width=10, state="readonly")
        t_shaping_combo.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(t_shaping_combo, "Text shaping engine: complex = HarfBuzz advanced shaping (kerning, ligatures, CJK); simple = standard.")

        ttk.Label(t_row0, text="Brightness:").pack(side=tk.LEFT, padx=(0, 5))
        t_b_entry = ttk.Entry(t_row0, textvariable=self.nvencc_subburn_brightness_var, width=6)
        t_b_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(t_b_entry, "Overall brightness adjustment for burned subtitles/titles (-1.0 to 1.0, default 0.0). Useful to dim subtitles on HDR.")

        ttk.Label(t_row0, text="Contrast:").pack(side=tk.LEFT, padx=(0, 5))
        t_c_entry = ttk.Entry(t_row0, textvariable=self.nvencc_subburn_contrast_var, width=6)
        t_c_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(t_c_entry, "Overall contrast multiplier for burned subtitles/titles (-2.0 to 2.0, default 1.0).")

        t_row1 = ttk.Frame(nvencc_title_pane.container)
        t_row1.pack(fill=tk.X, pady=2)
        ttk.Label(t_row1, text="Transparency:").pack(side=tk.LEFT, padx=(0, 5))
        t_t_entry = ttk.Entry(t_row1, textvariable=self.nvencc_subburn_transparency_var, width=6)
        t_t_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(t_t_entry, "Additional overall transparency for burned subtitles/titles (0.0 = fully opaque, 1.0 = invisible).")

        ttk.Label(t_row1, text="Time Offset (s):").pack(side=tk.LEFT, padx=(0, 5))
        t_ts_entry = ttk.Entry(t_row1, textvariable=self.nvencc_subburn_ts_offset_var, width=6)
        t_ts_entry.pack(side=tk.LEFT, padx=(0, 5))
        ToolTip(t_ts_entry, "Add timestamp offset in seconds to subtitle timestamps (e.g. 0.5 or -1.0).")

    def _populate_title_fonts(self):
        try:
            import tkinter.font as tkFont
            fonts = sorted(set(tkFont.families()))
            self.title_font_combo['values'] = fonts
        except Exception:
            pass

    def setup_subtitle_tab(self, parent):
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill=tk.X, pady=(0, 10))
        def _on_burn_sub_toggle():
            self._update_selected_jobs("burn_subtitles")
            self._refresh_sdr_to_hdr_state()

        self.burn_subtitles_cb = ttk.Checkbutton(action_frame, text="Enable Subtitle Burning",
                                                 variable=self.burn_subtitles_var,
                                                 command=_on_burn_sub_toggle)
        self.burn_subtitles_cb.pack(side=tk.LEFT)
        source_frame = ttk.LabelFrame(parent, text="Subtitle Source", padding=10)
        source_frame.pack(fill=tk.X, pady=(0, 10))
        source_row = ttk.Frame(source_frame)
        source_row.pack(fill=tk.X)
        ttk.Label(source_row, text="Subtitle File:").pack(side=tk.LEFT, padx=(0, 5))
        self.subtitle_path_entry = ttk.Entry(source_row, textvariable=self.subtitle_path_var, width=60)
        self.subtitle_path_entry.pack(side=tk.LEFT, padx=(0, 5), fill=tk.X, expand=True)
        self.subtitle_browse_btn = ttk.Button(source_row, text="Browse",
                                              command=self.browse_subtitle_file, width=8)
        self.subtitle_browse_btn.pack(side=tk.LEFT, padx=(0, 5))
        self.subtitle_detect_btn = ttk.Button(source_row, text="Detect",
                                              command=self.detect_subtitle_for_selected, width=8)
        self.subtitle_detect_btn.pack(side=tk.LEFT)
        main_style_group = ttk.LabelFrame(parent, text="Subtitle Styling", padding=10)
        main_style_group.pack(fill=tk.BOTH, expand=True)
        general_style_frame = ttk.LabelFrame(main_style_group, text="General Style", padding=10)
        general_style_frame.pack(fill=tk.X, pady=5)
        pipeline_frame = ttk.Frame(general_style_frame)
        pipeline_frame.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(pipeline_frame, text="Pipeline:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(pipeline_frame, text="CPU (libass Live)",
                        variable=self.subtitle_pipeline_var, value="cpu_libass",
                        command=lambda: self._update_selected_jobs("subtitle_pipeline")).pack(side=tk.LEFT)
        ttk.Radiobutton(pipeline_frame, text="GPU (Direct CUDA)",
                        variable=self.subtitle_pipeline_var, value="gpu_cuda",
                        command=lambda: self._update_selected_jobs("subtitle_pipeline")).pack(side=tk.LEFT, padx=10)
        self.check_font_compatibility_cb = ttk.Checkbutton(
            pipeline_frame, text="Check Font Compatibility",
            variable=self.subtitle_check_font_compatibility_var,
            command=lambda: self._update_selected_jobs("subtitle_check_font_compatibility"))
        self.check_font_compatibility_cb.pack(side=tk.LEFT, padx=10)
        font_frame = ttk.Frame(general_style_frame)
        font_frame.pack(fill=tk.X, pady=2)
        font_row1 = ttk.Frame(font_frame)
        font_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(font_row1, text="Font:").pack(side=tk.LEFT, padx=(0, 19))
        self.font_combo = ttk.Combobox(font_row1, textvariable=self.subtitle_font_var, width=25)
        self.font_combo.pack(side=tk.LEFT, padx=5)
        self.font_combo.bind("<<ComboboxSelected>>",
                             lambda e: self._update_selected_jobs("subtitle_font"))
        self.populate_fonts()
        ttk.Label(font_row1, text="Size:").pack(side=tk.LEFT, padx=(10, 5))
        font_size_entry = ttk.Entry(font_row1, textvariable=self.subtitle_font_size_var, width=5)
        font_size_entry.pack(side=tk.LEFT)
        ttk.Label(font_row1, text="(1080p ref, auto-scales)").pack(side=tk.LEFT, padx=(6, 0))

        self.language_font_btn = ttk.Button(font_row1, text="Lang Overrides...", command=self.open_language_font_overrides_dialog)
        self.language_font_btn.pack(side=tk.LEFT, padx=(10, 0))

        font_row2 = ttk.Frame(font_frame)
        font_row2.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(font_row2, text="Kerning:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(font_row2, textvariable=self.subtitle_spacing_var, width=4).pack(side=tk.LEFT)
        ttk.Label(font_row2, text="Line Spacing:").pack(side=tk.LEFT, padx=(15, 5))
        ttk.Entry(font_row2, textvariable=self.subtitle_line_spacing_var, width=4).pack(side=tk.LEFT)

        style_frame = ttk.Frame(general_style_frame)
        style_frame.pack(fill=tk.X, pady=2)
        ttk.Checkbutton(style_frame, text="Bold", variable=self.subtitle_bold_var,
                        command=lambda: self._update_selected_jobs("subtitle_bold")).pack(side=tk.LEFT)
        ttk.Checkbutton(style_frame, text="Italic", variable=self.subtitle_italic_var,
                        command=lambda: self._update_selected_jobs("subtitle_italic")
                        ).pack(side=tk.LEFT, padx=15)
        ttk.Checkbutton(style_frame, text="Underline", variable=self.subtitle_underline_var,
                        command=lambda: self._update_selected_jobs("subtitle_underline")).pack(side=tk.LEFT)
        align_frame = ttk.Frame(general_style_frame)
        align_frame.pack(fill=tk.X, pady=2)
        align_sub_row1 = ttk.Frame(align_frame)
        align_sub_row1.pack(fill=tk.X, pady=(0, 2))
        ttk.Label(align_sub_row1, text="Align:").pack(side=tk.LEFT, padx=(0, 15))
        ttk.Radiobutton(align_sub_row1, text="Top", variable=self.subtitle_alignment_var, value="top",
                        command=lambda: self._update_selected_jobs("subtitle_alignment")).pack(side=tk.LEFT)
        ttk.Radiobutton(align_sub_row1, text="Mid", variable=self.subtitle_alignment_var, value="middle",
                        command=lambda: self._update_selected_jobs("subtitle_alignment")
                        ).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(align_sub_row1, text="Bot", variable=self.subtitle_alignment_var, value="bottom",
                        command=lambda: self._update_selected_jobs("subtitle_alignment")).pack(side=tk.LEFT)
        self.seam_align_rb = ttk.Radiobutton(align_sub_row1, text="At Seam (Hybrid Only)",
                                             variable=self.subtitle_alignment_var, value="seam",
                                             command=lambda: self._update_selected_jobs("subtitle_alignment"))
        self.seam_align_rb.pack(side=tk.LEFT, padx=5)
        self.seam_align_rb.config(state="disabled")
        self.seam_h_lbl = ttk.Label(align_sub_row1, text="H-Offset:")
        self.seam_h_lbl.pack(side=tk.LEFT, padx=(5, 2))
        self.seam_h_entry = ttk.Entry(align_sub_row1,
                                      textvariable=self.subtitle_seam_h_offset_var, width=5)
        self.seam_h_entry.pack(side=tk.LEFT)
        self.seam_v_lbl = ttk.Label(align_sub_row1, text="V-Offset:")
        self.seam_v_lbl.pack(side=tk.LEFT, padx=(5, 2))
        self.seam_v_entry = ttk.Entry(align_sub_row1,
                                      textvariable=self.subtitle_seam_v_offset_var, width=5)
        self.seam_v_entry.pack(side=tk.LEFT)
        align_sub_row2 = ttk.Frame(align_frame)
        align_sub_row2.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(align_sub_row2, text="Margins:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(align_sub_row2, text="V-Margin:").pack(side=tk.LEFT, padx=(5, 2))
        margin_v_entry = ttk.Entry(align_sub_row2, textvariable=self.subtitle_margin_v_var, width=5)
        margin_v_entry.pack(side=tk.LEFT)
        ttk.Label(align_sub_row2, text="L-Margin:").pack(side=tk.LEFT, padx=(10, 2))
        margin_l_entry = ttk.Entry(align_sub_row2, textvariable=self.subtitle_margin_l_var, width=5)
        margin_l_entry.pack(side=tk.LEFT)
        ttk.Label(align_sub_row2, text="R-Margin:").pack(side=tk.LEFT, padx=(10, 2))
        margin_r_entry = ttk.Entry(align_sub_row2, textvariable=self.subtitle_margin_r_var, width=5)
        margin_r_entry.pack(side=tk.LEFT)
        reformat_frame = ttk.LabelFrame(main_style_group, text="Line Formatting", padding=10)
        reformat_frame.pack(fill=tk.X, pady=5)
        ttk.Checkbutton(reformat_frame, text="Reformat to Single Wrapped Line",
                        variable=self.reformat_subtitles_var,
                        command=lambda: [self._update_selected_jobs("reformat_subtitles"),
                                         self.toggle_wrap_limit_entry()]).pack(side=tk.LEFT)
        ttk.Checkbutton(reformat_frame, text="Keep subtitle line breaks when wrapping",
                        variable=self.multiline_wrap_var,
                        command=lambda: self.toggle_wrap_limit_entry()).pack(side=tk.LEFT)
        ttk.Label(reformat_frame, text="Wrap at:").pack(side=tk.LEFT, padx=(10, 5))
        self.wrap_limit_entry = ttk.Entry(reformat_frame, textvariable=self.wrap_limit_var, width=5)
        self.wrap_limit_entry.pack(side=tk.LEFT)
        ttk.Label(reformat_frame, text="chars").pack(side=tk.LEFT, padx=(2, 0))
        ttk.Label(reformat_frame, text="Max lines:").pack(side=tk.LEFT, padx=(12, 5))
        ttk.Entry(reformat_frame, textvariable=self.subtitle_max_lines_var, width=5).pack(side=tk.LEFT)
        ttk.Label(reformat_frame, text="(0 = unlimited)").pack(side=tk.LEFT, padx=(2, 0))
        fill_pane = CollapsiblePane(main_style_group, "Fill Properties", initial_state='expanded')
        fill_pane.pack(fill=tk.X, pady=2, padx=2)
        outline_pane = CollapsiblePane(main_style_group, "Outline Properties")
        outline_pane.pack(fill=tk.X, pady=2, padx=2)
        shadow_pane = CollapsiblePane(main_style_group, "Shadow Properties")
        shadow_pane.pack(fill=tk.X, pady=2, padx=2)
        fill_pane.container.columnconfigure(4, weight=1)
        ttk.Label(fill_pane.container, text="Color:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.fill_swatch = tk.Label(fill_pane.container, text="    ", bg=self.fill_color_var.get(),
                                    relief="sunken")
        self.fill_swatch.grid(row=0, column=1)
        ttk.Button(fill_pane.container, text="..",
                   command=lambda: self.choose_color(self.fill_color_var, self.fill_swatch, "fill_color"),
                   width=3).grid(row=0, column=2, padx=5)
        ttk.Label(fill_pane.container, text="Alpha:").grid(row=0, column=3, sticky="w", padx=(10, 5))
        ttk.Scale(fill_pane.container, from_=0, to=255, orient=tk.HORIZONTAL,
                  variable=self.fill_alpha_var,
                  command=lambda val: self._update_selected_jobs("fill_alpha")
                  ).grid(row=0, column=4, sticky="ew")
        outline_pane.container.columnconfigure(4, weight=1)
        ttk.Label(outline_pane.container, text="Color:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.outline_swatch = tk.Label(outline_pane.container, text="    ",
                                       bg=self.outline_color_var.get(), relief="sunken")
        self.outline_swatch.grid(row=0, column=1)
        ttk.Button(outline_pane.container, text="..",
                   command=lambda: self.choose_color(self.outline_color_var, self.outline_swatch,
                                                     "outline_color"), width=3).grid(row=0, column=2, padx=5)
        ttk.Label(outline_pane.container, text="Alpha:").grid(row=0, column=3, sticky="w", padx=(10, 5))
        ttk.Scale(outline_pane.container, from_=0, to=255, orient=tk.HORIZONTAL,
                  variable=self.outline_alpha_var,
                  command=lambda val: self._update_selected_jobs("outline_alpha")
                  ).grid(row=0, column=4, sticky="ew")
        ttk.Label(outline_pane.container, text="Width:").grid(row=1, column=0, sticky="w", pady=(5, 0))
        ttk.Entry(outline_pane.container, textvariable=self.outline_width_var, width=5).grid(
            row=1, column=1, columnspan=2, sticky="w", pady=(5, 0), padx=(0, 5))
        shadow_pane.container.columnconfigure(4, weight=1)
        ttk.Label(shadow_pane.container, text="Color:").grid(row=0, column=0, sticky="w", padx=(0, 5))
        self.shadow_swatch = tk.Label(shadow_pane.container, text="    ",
                                      bg=self.shadow_color_var.get(), relief="sunken")
        self.shadow_swatch.grid(row=0, column=1)
        ttk.Button(shadow_pane.container, text="..",
                   command=lambda: self.choose_color(self.shadow_color_var, self.shadow_swatch,
                                                     "shadow_color"), width=3).grid(row=0, column=2, padx=5)
        sub_shad_alpha_lbl = ttk.Label(shadow_pane.container, text="Alpha:")
        sub_shad_alpha_lbl.grid(row=0, column=3, sticky="w", padx=(10, 5))
        ToolTip(sub_shad_alpha_lbl, "Shadow Alpha: 0 = fully opaque (solid), 255 = fully transparent (invisible).")
        sub_shad_scale = ttk.Scale(shadow_pane.container, from_=0, to=255, orient=tk.HORIZONTAL,
                  variable=self.shadow_alpha_var,
                  command=lambda val: self._update_selected_jobs("shadow_alpha")
                  )
        sub_shad_scale.grid(row=0, column=4, sticky="ew")
        ToolTip(sub_shad_scale, "Shadow Alpha: 0 = fully opaque (solid), 255 = fully transparent (invisible).")

        # Row 1: Mode & Offsets
        row1_frame = ttk.Frame(shadow_pane.container)
        row1_frame.grid(row=1, column=0, columnspan=5, sticky="w", pady=(5, 0))
        ttk.Label(row1_frame, text="Mode:").pack(side=tk.LEFT, padx=(0, 5))
        mode_cb = ttk.Combobox(row1_frame, textvariable=self.subtitle_border_style_var,
                               values=["1 - Drop Shadow", "3 - Bounding Box"], width=17, state="readonly")
        mode_cb.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(mode_cb, "Border / Shadow Style: 1 = Outline with Drop Shadow, 3 = Opaque/Translucent Bounding Box around text.")
        ttk.Label(row1_frame, text="Offset X:").pack(side=tk.LEFT)
        ttk.Entry(row1_frame, textvariable=self.shadow_offset_x_var, width=5).pack(side=tk.LEFT, padx=(5, 10))
        ttk.Label(row1_frame, text="Y:").pack(side=tk.LEFT)
        ttk.Entry(row1_frame, textvariable=self.shadow_offset_y_var, width=5).pack(side=tk.LEFT, padx=(5, 0))

        # Row 2: Blur, Blur Mode, Spread, Blur Shadow Only
        row2_frame = ttk.Frame(shadow_pane.container)
        row2_frame.grid(row=2, column=0, columnspan=5, sticky="w", pady=(5, 0))
        ttk.Label(row2_frame, text="Blur:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(row2_frame, textvariable=self.shadow_blur_var, width=5).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(row2_frame, text="Type:").pack(side=tk.LEFT, padx=(0, 5))
        blur_mode_cb = ttk.Combobox(row2_frame, textvariable=self.shadow_blur_mode_var,
                                    values=["gaussian", "edge"], width=9, state="readonly")
        blur_mode_cb.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(blur_mode_cb, "Blur mode: gaussian = LibASS \\blur (smooth gaussian diffusion), edge = LibASS \\be (fast edge box blur).")
        ttk.Label(row2_frame, text="Spread:").pack(side=tk.LEFT, padx=(0, 5))
        sub_spread_entry = ttk.Entry(row2_frame, textvariable=self.shadow_spread_var, width=5)
        sub_spread_entry.pack(side=tk.LEFT, padx=(0, 10))
        ToolTip(sub_spread_entry, "Shadow Spread: Expands (+) or contracts (-) the shadow silhouette size relative to text outline width.")
        ttk.Checkbutton(row2_frame, text="Blur Shadow Only", variable=self.shadow_blur_only_var,
                        command=lambda: self._update_selected_jobs("shadow_blur_only")
                        ).pack(side=tk.LEFT, padx=(5, 0))

        bg_pane = CollapsiblePane(main_style_group, "Background Properties")
        bg_pane.pack(fill=tk.X, pady=2, padx=2)
        bg_pane.container.columnconfigure(4, weight=1)
        ttk.Checkbutton(bg_pane.container, text="Enable Background Shape",
                        variable=self.subtitle_bg_enabled_var,
                        command=lambda: self._update_selected_jobs("subtitle_bg_enabled")
                        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=(0, 5), pady=(0, 5))
        mode_frame = ttk.Frame(bg_pane.container)
        mode_frame.grid(row=0, column=2, columnspan=3, sticky="w", padx=(10, 0), pady=(0, 5))
        ttk.Label(mode_frame, text="Mode:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(mode_frame, text="Per-Line Pill", variable=self.subtitle_bg_mode_var, value="pill",
                        command=lambda: self._update_selected_jobs("subtitle_bg_mode")
                        ).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Radiobutton(mode_frame, text="Single Box", variable=self.subtitle_bg_mode_var, value="box",
                        command=lambda: self._update_selected_jobs("subtitle_bg_mode")).pack(side=tk.LEFT)
        ttk.Label(bg_pane.container, text="Color:").grid(row=1, column=0, sticky="w", padx=(0, 5))
        self.subtitle_bg_swatch = tk.Label(bg_pane.container, text="    ",
                                            bg=self.subtitle_bg_color_var.get(), relief="sunken")
        self.subtitle_bg_swatch.grid(row=1, column=1)
        ttk.Button(bg_pane.container, text="..",
                   command=lambda: self.choose_color(self.subtitle_bg_color_var, self.subtitle_bg_swatch,
                                                     "subtitle_bg_color"), width=3).grid(row=1, column=2, padx=5)
        ttk.Label(bg_pane.container, text="Alpha:").grid(row=1, column=3, sticky="w", padx=(10, 5))
        ttk.Scale(bg_pane.container, from_=0, to=255, variable=self.subtitle_bg_alpha_var,
                  orient=tk.HORIZONTAL,
                  command=lambda v: self._update_selected_jobs("subtitle_bg_alpha")
                  ).grid(row=1, column=4, sticky="ew")
        dim_frame = ttk.Frame(bg_pane.container)
        dim_frame.grid(row=2, column=0, columnspan=5, sticky="w", pady=(5, 0))
        ttk.Label(dim_frame, text="Radius:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(dim_frame, textvariable=self.subtitle_bg_radius_var, width=5).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(dim_frame, text="Pad X:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(dim_frame, textvariable=self.subtitle_bg_pad_x_var, width=5).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(dim_frame, text="Pad Y:").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Entry(dim_frame, textvariable=self.subtitle_bg_pad_y_var, width=5).pack(side=tk.LEFT)

        nvencc_pane = CollapsiblePane(main_style_group, "NVEncC GPU Subburn Modifiers (Direct CUDA)",
                                      initial_state='collapsed')
        nvencc_pane.pack(fill=tk.X, pady=2, padx=2)

        row0 = ttk.Frame(nvencc_pane.container)
        row0.pack(fill=tk.X, pady=2)
        ttk.Label(row0, text="Shaping:").pack(side=tk.LEFT, padx=(0, 5))
        shaping_combo = ttk.Combobox(row0, textvariable=self.nvencc_subburn_shaping_var,
                                     values=["complex", "simple"], width=10, state="readonly")
        shaping_combo.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(shaping_combo, "Text shaping engine: complex = HarfBuzz advanced shaping (kerning, ligatures, CJK); simple = standard.")

        ttk.Label(row0, text="Brightness:").pack(side=tk.LEFT, padx=(0, 5))
        b_entry = ttk.Entry(row0, textvariable=self.nvencc_subburn_brightness_var, width=6)
        b_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(b_entry, "Overall brightness adjustment for burned subtitles (-1.0 to 1.0, default 0.0). Useful to dim subtitles on HDR.")

        ttk.Label(row0, text="Contrast:").pack(side=tk.LEFT, padx=(0, 5))
        c_entry = ttk.Entry(row0, textvariable=self.nvencc_subburn_contrast_var, width=6)
        c_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(c_entry, "Overall contrast multiplier for burned subtitles (-2.0 to 2.0, default 1.0).")

        row1 = ttk.Frame(nvencc_pane.container)
        row1.pack(fill=tk.X, pady=2)
        ttk.Label(row1, text="Transparency:").pack(side=tk.LEFT, padx=(0, 5))
        t_entry = ttk.Entry(row1, textvariable=self.nvencc_subburn_transparency_var, width=6)
        t_entry.pack(side=tk.LEFT, padx=(0, 15))
        ToolTip(t_entry, "Additional overall transparency for burned subtitles (0.0 = fully opaque, 1.0 = invisible).")

        ttk.Label(row1, text="Time Offset (s):").pack(side=tk.LEFT, padx=(0, 5))
        ts_entry = ttk.Entry(row1, textvariable=self.nvencc_subburn_ts_offset_var, width=6)
        ts_entry.pack(side=tk.LEFT, padx=(0, 5))
        ToolTip(ts_entry, "Add timestamp offset in seconds to subtitle timestamps (e.g. 0.5 or -1.0).")

    def setup_button_row(self, parent):
        style = ttk.Style(self.root)
        style.configure("Start.TButton", font=("Arial", 10, "bold"), padding=5)
        style.map("Start.TButton",
                  foreground=[('!disabled', 'green')],
                  background=[('!disabled', '#4CAF50'), ('active', '#58c05c')])
        self.start_button = ttk.Button(parent, text="Start Processing", command=self.start_processing,
                                       style="Start.TButton")
        self.start_button.pack(side=tk.LEFT, padx=5, ipady=5)
        self.test_button = ttk.Button(parent, text="Test Render (5s)", command=self.test_render,
                                      style="Start.TButton")
        self.test_button.pack(side=tk.LEFT, padx=5, ipady=5)
        self.test_chapters_cb = ttk.Checkbutton(
            parent, text="Test Chapters:", variable=self.test_all_chapters_var
        )
        self.test_chapters_cb.pack(side=tk.LEFT, padx=(6, 2))
        ToolTip(
            self.test_chapters_cb,
            "Unchecked (default): Test Render (5s) only tests Chapter 1.\n"
            "Checked: tests ALL chapters (if box is blank) or specific 1-based chapters (e.g. 2, 1,3,5, or 2-4).",
        )
        self.test_chapters_entry = ttk.Entry(parent, textvariable=self.test_chapters_spec_var, width=8)
        self.test_chapters_entry.pack(side=tk.LEFT, padx=(0, 4))
        self.test_chapters_entry.bind("<KeyRelease>", lambda _e: self._on_test_chapters_spec_edit())
        ToolTip(self.test_chapters_entry, "Leave blank for ALL chapters, or enter 1-based chapters/ranges (e.g. 2 or 1,3,5 or 2-4)")
        self.generate_log_checkbox = ttk.Checkbutton(parent, text="Generate Log File",
                                                     variable=self.generate_log_var,
                                                     command=lambda: self._update_selected_jobs("generate_log"))
        self.generate_log_checkbox.pack(side=tk.LEFT, padx=(10, 0))
        self.close_gui_checkbox = ttk.Checkbutton(parent, text="Close GUI on Processing",
                                                  variable=self.close_gui_var,
                                                  command=lambda: self._update_selected_jobs(
                                                      "close_gui_on_processing"))
        self.close_gui_checkbox.pack(side=tk.LEFT, padx=(10, 0))
        self.hibernate_checkbox = ttk.Checkbutton(parent, text="Hibernate When Done",
                                                  variable=self.hibernate_when_done_var,
                                                  command=self._on_hibernate_when_done_toggle)
        self.hibernate_checkbox.pack(side=tk.LEFT, padx=(10, 0))

    def _on_hibernate_when_done_toggle(self):
        self._hibernate_user_set = True
        val = bool(self.hibernate_when_done_var.get())
        for job in getattr(self, "processing_jobs", []):
            if isinstance(job.get("options"), dict):
                job["options"]["hibernate_when_done"] = val

    def open_language_font_overrides_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Language Font Overrides")
        dialog.geometry("500x350")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Map subtitle language suffixes (e.g., '-zh', '-jp') to specific fonts.").pack(pady=(10, 5))

        list_frame = ttk.Frame(dialog)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        tree = ttk.Treeview(list_frame, columns=("Suffix", "Font"), show="headings", height=10)
        tree.heading("Suffix", text="Suffix")
        tree.heading("Font", text="Font Family")
        tree.column("Suffix", width=100, anchor=tk.CENTER)
        tree.column("Font", width=350)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def refresh_list():
            for row in tree.get_children():
                tree.delete(row)
            for suffix, font_name in self.language_font_overrides.items():
                tree.insert("", tk.END, values=(suffix, font_name))
        refresh_list()

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)

        def add_override():
            add_dialog = tk.Toplevel(dialog)
            add_dialog.title("Add Override")
            add_dialog.geometry("350x150")
            add_dialog.transient(dialog)
            add_dialog.grab_set()

            ttk.Label(add_dialog, text="Suffix (e.g. -zh):").grid(row=0, column=0, padx=10, pady=10, sticky="w")
            suffix_entry = ttk.Entry(add_dialog, width=15)
            suffix_entry.grid(row=0, column=1, padx=10, pady=10, sticky="ew")

            ttk.Label(add_dialog, text="Font:").grid(row=1, column=0, padx=10, pady=10, sticky="w")
            font_combo = ttk.Combobox(add_dialog, values=sorted(list(font.families())), width=30)
            font_combo.grid(row=1, column=1, padx=10, pady=10, sticky="ew")

            def save_new():
                s = suffix_entry.get().strip()
                f = font_combo.get().strip()
                if s and f:
                    self.language_font_overrides[s] = f
                    self._update_selected_jobs('language_font_overrides')
                    refresh_list()
                    add_dialog.destroy()

            ttk.Button(add_dialog, text="Save", command=save_new).grid(row=2, column=1, pady=10, sticky="e", padx=10)

            ttk.Button(add_dialog, text="Save", command=save_new).grid(row=2, column=1, pady=10, sticky="e", padx=10)

        def edit_override():
            selected = tree.selection()
            if not selected:
                return

            item = tree.item(selected[0])
            old_suffix = item['values'][0]
            old_font = item['values'][1]

            edit_dialog = tk.Toplevel(dialog)
            edit_dialog.title("Edit Override")
            edit_dialog.geometry("350x150")
            edit_dialog.transient(dialog)
            edit_dialog.grab_set()

            ttk.Label(edit_dialog, text="Suffix (e.g. -zh):").grid(row=0, column=0, padx=10, pady=10, sticky="w")
            suffix_entry = ttk.Entry(edit_dialog, width=15)
            suffix_entry.insert(0, old_suffix)
            suffix_entry.grid(row=0, column=1, padx=10, pady=10, sticky="ew")

            ttk.Label(edit_dialog, text="Font:").grid(row=1, column=0, padx=10, pady=10, sticky="w")
            font_combo = ttk.Combobox(edit_dialog, values=sorted(list(font.families())), width=30)
            font_combo.set(old_font)
            font_combo.grid(row=1, column=1, padx=10, pady=10, sticky="ew")

            def save_edit():
                s = suffix_entry.get().strip()
                f = font_combo.get().strip()
                if s and f:
                    # Remove the old key if the suffix changed
                    if s != old_suffix and old_suffix in self.language_font_overrides:
                        del self.language_font_overrides[old_suffix]
                    self.language_font_overrides[s] = f
                    self._update_selected_jobs('language_font_overrides')
                    refresh_list()
                    edit_dialog.destroy()

            ttk.Button(edit_dialog, text="Save", command=save_edit).grid(row=2, column=1, pady=10, sticky="e", padx=10)

        def remove_override():
            selected = tree.selection()
            if selected:
                item = tree.item(selected[0])
                suffix = item['values'][0]
                if suffix in self.language_font_overrides:
                    del self.language_font_overrides[suffix]
                    self._update_selected_jobs('language_font_overrides')
                    refresh_list()

        ttk.Button(btn_frame, text="Add...", command=add_override).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Edit...", command=edit_override).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Remove", command=remove_override).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Close", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)

    def open_title_language_font_overrides_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Title Language Font Overrides")
        dialog.geometry("500x350")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Map subtitle language suffixes (e.g., '-zh', '-jp') to specific title fonts.").pack(pady=(10, 5))

        list_frame = ttk.Frame(dialog)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        tree = ttk.Treeview(list_frame, columns=("Suffix", "Font"), show="headings", height=10)
        tree.heading("Suffix", text="Suffix")
        tree.heading("Font", text="Font Family")
        tree.column("Suffix", width=100, anchor=tk.CENTER)
        tree.column("Font", width=350)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def refresh_list():
            for row in tree.get_children():
                tree.delete(row)
            for suffix, font_name in self.title_language_font_overrides.items():
                tree.insert("", tk.END, values=(suffix, font_name))
        refresh_list()

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)

        def add_override():
            add_dialog = tk.Toplevel(dialog)
            add_dialog.title("Add Title Override")
            add_dialog.geometry("350x150")
            add_dialog.transient(dialog)
            add_dialog.grab_set()

            ttk.Label(add_dialog, text="Suffix (e.g. -zh):").grid(row=0, column=0, padx=10, pady=10, sticky="w")
            suffix_entry = ttk.Entry(add_dialog, width=15)
            suffix_entry.grid(row=0, column=1, padx=10, pady=10, sticky="ew")

            ttk.Label(add_dialog, text="Font:").grid(row=1, column=0, padx=10, pady=10, sticky="w")
            font_combo = ttk.Combobox(add_dialog, values=sorted(list(font.families())), width=30)
            font_combo.grid(row=1, column=1, padx=10, pady=10, sticky="ew")

            def save_new():
                s = suffix_entry.get().strip()
                f = font_combo.get().strip()
                if s and f:
                    self.title_language_font_overrides[s] = f
                    self._update_selected_jobs('title_language_font_overrides')
                    refresh_list()
                    add_dialog.destroy()

            ttk.Button(add_dialog, text="Save", command=save_new).grid(row=2, column=1, pady=10, sticky="e", padx=10)

        def edit_override():
            selected = tree.selection()
            if not selected:
                return

            item = tree.item(selected[0])
            old_suffix = item['values'][0]
            old_font = item['values'][1]

            edit_dialog = tk.Toplevel(dialog)
            edit_dialog.title("Edit Title Override")
            edit_dialog.geometry("350x150")
            edit_dialog.transient(dialog)
            edit_dialog.grab_set()

            ttk.Label(edit_dialog, text="Suffix (e.g. -zh):").grid(row=0, column=0, padx=10, pady=10, sticky="w")
            suffix_entry = ttk.Entry(edit_dialog, width=15)
            suffix_entry.insert(0, old_suffix)
            suffix_entry.grid(row=0, column=1, padx=10, pady=10, sticky="ew")

            ttk.Label(edit_dialog, text="Font:").grid(row=1, column=0, padx=10, pady=10, sticky="w")
            font_combo = ttk.Combobox(edit_dialog, values=sorted(list(font.families())), width=30)
            font_combo.set(old_font)
            font_combo.grid(row=1, column=1, padx=10, pady=10, sticky="ew")

            def save_edit():
                s = suffix_entry.get().strip()
                f = font_combo.get().strip()
                if s and f:
                    if s != old_suffix and old_suffix in self.title_language_font_overrides:
                        del self.title_language_font_overrides[old_suffix]
                    self.title_language_font_overrides[s] = f
                    self._update_selected_jobs('title_language_font_overrides')
                    refresh_list()
                    edit_dialog.destroy()

            ttk.Button(edit_dialog, text="Save", command=save_edit).grid(row=2, column=1, pady=10, sticky="e", padx=10)

        def remove_override():
            selected = tree.selection()
            if selected:
                item = tree.item(selected[0])
                suffix = item['values'][0]
                if suffix in self.title_language_font_overrides:
                    del self.title_language_font_overrides[suffix]
                    self._update_selected_jobs('title_language_font_overrides')
                    refresh_list()

        ttk.Button(btn_frame, text="Add...", command=add_override).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Edit...", command=edit_override).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Remove", command=remove_override).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Close", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)

    def populate_fonts(self):
        try:
            fonts = sorted(list(font.families()))
            self.font_combo['values'] = fonts
            if DEFAULT_SUBTITLE_FONT in fonts:
                self.font_combo.set(DEFAULT_SUBTITLE_FONT)
            elif fonts:
                self.font_combo.set(fonts[0])
        except Exception:
            self.font_combo['values'] = [DEFAULT_SUBTITLE_FONT]
            self.font_combo.set(DEFAULT_SUBTITLE_FONT)

    def choose_color(self, color_var, swatch_label, key_to_update):
        initial_color = color_var.get()
        color_code = colorchooser.askcolor(title="Choose color", initialcolor=initial_color)
        if color_code and color_code[1]:
            hex_color = color_code[1]
            color_var.set(hex_color)
            swatch_label.config(bg=hex_color)
            self._update_selected_jobs(key_to_update)

    def toggle_wrap_limit_entry(self):
        if self.reformat_subtitles_var.get() or self.multiline_wrap_var.get():
            self.wrap_limit_entry.config(state="normal")
        else:
            self.wrap_limit_entry.config(state="disabled")

    def update_subtitle_pipeline_ui(self, *args):
        mode = self.subtitle_pipeline_var.get()
        if hasattr(self, "check_font_compatibility_cb"):
            if mode == "gpu_cuda":
                self.check_font_compatibility_cb.config(state="disabled")
            else:
                self.check_font_compatibility_cb.config(state="normal")

    def browse_lut_file(self):
        file_path = filedialog.askopenfilename(title="Select LUT File",
                                               filetypes=[("LUT files", "*.cube;*.3dl;*.dat"),
                                                          ("All files", "*.*")])
        if file_path:
            self.lut_file_var.set(file_path)
            self._update_selected_jobs("lut_file")

    def browse_sofa_file(self):
        file_path = filedialog.askopenfilename(title="Select SOFA File",
                                               filetypes=[("SOFA Files", "*.sofa"), ("All Files", "*.*")])
        if file_path:
            self.sofa_file_var.set(file_path)
            self._update_selected_jobs("sofa_file")

    @staticmethod
    def _parse_sofa_speakers(speakers_str):
        result = {}
        if not speakers_str:
            return result
        for part in speakers_str.split("|"):
            part = part.strip()
            if not part:
                continue
            tokens = part.split()
            if len(tokens) >= 2:
                result[tokens[0]] = tokens[1]
        return result

    def _build_sofa_speakers_string(self):
        return "|".join(f"{name} {self.sofa_spk_vars[name].get()}"
                        for name in SOFA_SPEAKER_ORDER)

    def browse_subtitle_file(self):
        file_path = filedialog.askopenfilename(title="Select Subtitle File",
                                               filetypes=[("Subtitle files", "*.srt;*.ass;*.ssa"),
                                                          ("All files", "*.*")])
        if file_path:
            self.subtitle_path_var.set(file_path)

    def _on_subtitle_path_change(self):
        if self._suppress_subtitle_path_trace:
            return
        self._apply_subtitle_path_to_selected(self.subtitle_path_var.get())

    def _build_display_tag_for_subtitle(self, subtitle_path):
        if not subtitle_path:
            return "[No Subtitles]"
        if subtitle_path.startswith("embedded:"):
            return f"[Embedded: {subtitle_path.split(':', 1)[1]}]"
        return f"(Custom: {os.path.basename(subtitle_path)})"

    def _detect_title_text_for_job(self, job):
        options = job.get("options", {})
        _, detected_title = find_title_json_file(
            job.get("video_path"), job.get("subtitle_path"),
            options.get("title_json_suffix", ""),
            remove_hashtags=options.get("title_remove_hashtags", DEFAULT_TITLE_REMOVE_HASHTAGS),
            keep_emoji=options.get("title_enable_emoji", DEFAULT_TITLE_ENABLE_EMOJI))
        return detected_title

    def _autofill_title_for_job(self, job, force=False):
        # v8.65: JSON detection overrides any title that was not typed by the
        # user for this job (e.g. one leaked from a preset or detected for a
        # different subtitle). Manual titles win unless force=True (Detect).
        options = job.get("options", {})
        if not force and not options.get("title_autodetect", DEFAULT_TITLE_AUTODETECT):
            return False
        current_title = (options.get("title_override_text", "") or "").strip()
        title_source = options.get("_title_source")
        if current_title and title_source == TITLE_SOURCE_MANUAL and not force:
            return False
        detected_title = self._detect_title_text_for_job(job)
        if not detected_title:
            # A stale auto-detected title (e.g. subtitle changed) must not
            # survive; clearing it lets title_fallback_text apply.
            if title_source == TITLE_SOURCE_DETECTED:
                options["title_override_text"] = ""
                options.pop("_title_source", None)
            return False
        options["title_override_text"] = detected_title
        options["_title_source"] = TITLE_SOURCE_DETECTED
        return True

    def _set_title_override_var_silently(self, value):
        # Update the Title box without marking the selected jobs as manual.
        self._suppress_title_manual_mark = True
        try:
            self.title_override_var.set(value)
        finally:
            self._suppress_title_manual_mark = False

    def _on_title_override_edit(self):
        if self._is_loading_job_to_gui or self._suppress_title_manual_mark:
            return
        selected_indices = self.job_listbox.curselection()
        if not selected_indices:
            return
        text = self.title_override_var.get()
        for index in selected_indices:
            options = self.processing_jobs[index]['options']
            options["title_override_text"] = text
            if text.strip():
                options["_title_source"] = TITLE_SOURCE_MANUAL
            else:
                # Clearing the box hands control back to auto-detection.
                options.pop("_title_source", None)

    def _carry_over_job_title(self, old_options, new_options):
        # v8.65: keep a job's own title when its options are replaced
        # wholesale (preset save/load/apply).
        for key in PER_JOB_TITLE_KEYS:
            if key in old_options:
                new_options[key] = old_options[key]
            else:
                new_options.pop(key, None)

    def _refresh_title_var_from_selection(self):
        selected_indices = self.job_listbox.curselection()
        if selected_indices:
            self._set_title_override_var_silently(
                self.processing_jobs[selected_indices[0]]['options'].get("title_override_text", ""))

    def detect_title_for_selected(self, force=False):
        selected_indices = self.job_listbox.curselection()
        if not selected_indices:
            return
        updated = 0
        for index in selected_indices:
            job = self.processing_jobs[index]
            if self._autofill_title_for_job(job, force=force):
                updated += 1
        if updated == 0:
            messagebox.showinfo("No Title Found",
                                "No matching title was detected from JSON for the selected job(s).")
        else:
            self.update_status(f"Detected titles for {updated} job(s).")
        self._refresh_title_var_from_selection()

    def _on_title_autodetect_toggle(self):
        self._update_selected_jobs("title_autodetect")
        if self.title_autodetect_var.get():
            self.detect_title_for_selected(force=False)

    def _apply_subtitle_to_job(self, index, subtitle_path, display_tag):
        job = self.processing_jobs[index]
        job["subtitle_path"] = subtitle_path
        self._autofill_title_for_job(job, force=False)
        job["display_tag"] = display_tag
        base_name = os.path.basename(job["video_path"])
        preset_name = job.get("preset_name", "")
        job["display_name"] = f"{base_name} {display_tag} [{preset_name}]".strip()
        self.job_listbox.delete(index)
        self.job_listbox.insert(index, job["display_name"])
        self.job_listbox.selection_set(index)

    def _apply_subtitle_path_to_selected(self, raw_path, display_tag=None):
        selected_indices = self.job_listbox.curselection()
        if not selected_indices:
            return
        subtitle_path = raw_path.strip()
        if not subtitle_path:
            subtitle_path = None
        for index in selected_indices:
            tag = display_tag if display_tag is not None else self._build_display_tag_for_subtitle(subtitle_path)
            self._apply_subtitle_to_job(index, subtitle_path, tag)

    def _matches_suffix_pattern(self, sub_item, patterns, match_basename=False):
        """Match a subtitle's suffix (or a video's basename when match_basename=True) against patterns."""
        if not patterns or not sub_item:
            return False
        sub_sfx = (sub_item.get('suffix') or '').lower().strip()
        sub_base = (sub_item.get('basename') or '').lower().strip()
        for raw_pat in patterns:
            pat = raw_pat.strip().lower()
            if not pat:
                if sub_sfx == "":
                    return True
                continue
            core = pat.lstrip('-_ .')
            candidates = {pat}
            if core:
                candidates.update({core, f"-{core}", f"_{core}", f".{core}"})
            for p in candidates:
                if sub_sfx == p or sub_sfx.endswith(p):
                    return True
                if match_basename and sub_base.endswith(p):
                    return True
        return False

    def _detect_subtitles_for_video_single(self, video_path, mock_dir=None, mock_basename=None, verbose=False):
        detected_subs = []
        if video_path and os.path.exists(video_path):
            dir_name = os.path.dirname(video_path)
            video_basename = os.path.splitext(os.path.basename(video_path))[0]
        else:
            dir_name = mock_dir
            video_basename = mock_basename
        if not dir_name or not os.path.isdir(dir_name) or not video_basename:
            return detected_subs
        prefixes = [video_basename]
        all_video_basenames = set()
        supported_exts = SUPPORTED_VIDEO_EXTS
        try:
            for item in os.listdir(dir_name):
                if os.path.splitext(item)[1].lower() in supported_exts:
                    all_video_basenames.add(os.path.splitext(item)[0].lower())
        except Exception:
            pass
        best_subs_by_suffix = {}
        try:
            all_dir_items = sorted(os.listdir(dir_name))
            sub_items = [it for it in all_dir_items if it.lower().endswith((".srt", ".ass", ".ssa"))]
            if verbose:
                print(f"  [SUB-SCAN] Folder '{dir_name}' | target prefix='{video_basename}' | "
                      f"{len(sub_items)} subtitle file(s) in folder")
            for item in sub_items:
                sub_basename = os.path.splitext(item)[0]
                sub_basename_lower = sub_basename.lower()
                matched_prefix = None
                matched_suffix = None
                skip_reason = None
                for prefix in prefixes:
                    prefix_lower = prefix.lower()
                    if sub_basename_lower == prefix_lower:
                        matched_prefix = prefix
                        matched_suffix = ""
                        break
                    elif sub_basename_lower.startswith(prefix_lower):
                        remainder = sub_basename[len(prefix):]
                        if remainder and remainder[0] in [' ', '.', '-', '_']:
                            belongs_to_other = False
                            claimed_by_other = None
                            for other_vid in all_video_basenames:
                                if len(other_vid) > len(prefix_lower) and \
                                        sub_basename_lower.startswith(other_vid):
                                    other_rem = sub_basename_lower[len(other_vid):]
                                    if not other_rem or other_rem[0] in [' ', '.', '-', '_']:
                                        belongs_to_other = True
                                        claimed_by_other = other_vid
                                        break
                            if belongs_to_other:
                                skip_reason = (f"starts with '{prefix}', but belongs to longer video "
                                               f"basename '{claimed_by_other}' in the same folder")
                                continue
                            matched_prefix = prefix
                            matched_suffix = remainder
                            break
                        else:
                            skip_reason = (f"starts with '{prefix}', but next character '{remainder[0]}' "
                                           f"is not a separator (' ', '.', '-', '_')")
                if matched_prefix is not None:
                    full_path = os.path.join(dir_name, item)
                    display_tag = ("(Default)" if matched_suffix == ""
                                   else f"({matched_suffix.strip()})")
                    prefix_len = len(matched_prefix)
                    if (matched_suffix not in best_subs_by_suffix or
                            prefix_len > best_subs_by_suffix[matched_suffix]['prefix_len']):
                        best_subs_by_suffix[matched_suffix] = {
                            'path': full_path,
                            'suffix': matched_suffix,
                            'display_tag': display_tag,
                            'basename': sub_basename,
                            'prefix_len': prefix_len,
                        }
                elif verbose:
                    if not skip_reason:
                        skip_reason = f"basename '{sub_basename}' does not start with video basename '{video_basename}'"
                    print(f"    [SUB-IGNORE] '{item}' -> {skip_reason}")
        except Exception as e:
            if verbose:
                print(f"    [SUB-WARN] Error scanning subtitles in '{dir_name}': {e}")
        for suffix in sorted(best_subs_by_suffix.keys()):
            sub_info = best_subs_by_suffix[suffix].copy()
            del sub_info['prefix_len']
            detected_subs.append(sub_info)
            if verbose:
                print(f"    [SUB-MATCH] External: '{os.path.basename(sub_info['path'])}' "
                      f"(suffix={sub_info['suffix']!r}, tag='{sub_info['display_tag']}')")
        if video_path and os.path.exists(video_path):
            embedded_subs = get_subtitle_stream_info(video_path)
            for relative_index, sub_stream in enumerate(embedded_subs):
                tags = sub_stream.get("tags", {})
                lang = tags.get("language", "und")
                title = tags.get("title", f"Track {sub_stream.get('index')}")
                emb_entry = {'path': f"embedded:{relative_index}", 'suffix': "",
                             'display_tag': f"[Embedded: {lang} - {title}]", 'basename': ""}
                detected_subs.append(emb_entry)
                if verbose:
                    print(f"    [SUB-MATCH] Embedded: {emb_entry['path']} "
                          f"(suffix='', tag='{emb_entry['display_tag']}')")
        return detected_subs

    def _get_duo_pair_rules(self, triggers=None):
        """Return (pairs, top_suffixes, bot_to_top) for Hybrid-Duo video pairing."""
        default_pairs = [("-top", "-bot"), ("_top", "_bot"), ("-left", "-right"), ("_left", "_right")]
        top_raw = (triggers or {}).get("duo_top_suffix") if triggers else None
        bot_raw = (triggers or {}).get("duo_bot_suffix") if triggers else None
        top_list = [s.strip() for s in top_raw.split(",") if s.strip()] if top_raw else []
        bot_list = [s.strip() for s in bot_raw.split(",") if s.strip()] if bot_raw else []
        if top_list or bot_list:
            if not top_list:
                top_list = [t for t, _ in default_pairs[:len(bot_list)]]
            if not bot_list:
                bot_list = [b for _, b in default_pairs[:len(top_list)]]
            pairs = []
            for idx, t in enumerate(top_list):
                b = bot_list[idx] if idx < len(bot_list) else bot_list[-1]
                pairs.append((t, b))
            bot_to_top = {b: t for t, b in pairs}
        else:
            pairs = default_pairs
            bot_to_top = {b: t for t, b in pairs}
            bot_to_top.update({"-bottom": "-top", "_bottom": "_top"})
        return pairs, [t for t, _ in pairs], bot_to_top

    def _match_duo_top_suffix(self, basename, triggers=None):
        """Return the matching top/left suffix if basename ends with one, else None."""
        _, top_suffixes, _ = self._get_duo_pair_rules(triggers)
        for s in top_suffixes:
            if basename.endswith(s):
                return s
        return None

    def _derive_duo_bot_path(self, file_path, triggers=None):
        """Derive the paired bottom/right video path from a top/left video path."""
        pairs, _, _ = self._get_duo_pair_rules(triggers)
        base_name, ext = os.path.splitext(file_path)
        for t, b in pairs:
            if base_name.endswith(t):
                return base_name[:-len(t)] + b + ext
        default_bot = pairs[0][1] if pairs else "-bot"
        return base_name + default_bot + ext

    def _detect_subtitles_for_video(self, video_path, verbose=False, triggers=None):
        base, ext = os.path.splitext(video_path)
        pairs, suffixes_top, bot_to_top = self._get_duo_pair_rules(triggers)
        suffixes_bot = list(bot_to_top.keys())
        is_paired = False
        prefix = None
        for s in suffixes_top + suffixes_bot:
            if base.endswith(s):
                is_paired = True
                prefix = base[:-len(s)]
                break
        if is_paired:
            if verbose:
                print(f"  [SUB-SCAN] '{os.path.basename(video_path)}' is a paired top/bottom video "
                      f"(shared prefix='{os.path.basename(prefix)}').")
            top_file = None
            bot_file = None
            for s in suffixes_top:
                candidate = prefix + s + ext
                if os.path.exists(candidate):
                    top_file = candidate
                    break
            if not top_file:
                top_file = prefix + (suffixes_top[0] if suffixes_top else "-top") + ext
            for s in suffixes_bot:
                candidate = prefix + s + ext
                if os.path.exists(candidate):
                    bot_file = candidate
                    break
            if not bot_file:
                bot_file = prefix + (pairs[0][1] if pairs else "-bot") + ext
            top_subs = self._detect_subtitles_for_video_single(top_file, verbose=verbose)
            bot_subs = self._detect_subtitles_for_video_single(bot_file, verbose=verbose)
            base_subs = self._detect_subtitles_for_video_single(
                None, mock_dir=os.path.dirname(video_path),
                mock_basename=os.path.basename(prefix), verbose=verbose)
            # Deduplicate by subtitle suffix (top > base > bot) so paired videos
            # don't produce duplicate jobs when both -top and -bot .srt files exist.
            combined = []
            seen_suffixes = set()
            for sub in top_subs + base_subs + bot_subs:
                sfx_key = (sub.get('suffix') or '').lower()
                if sfx_key not in seen_suffixes:
                    seen_suffixes.add(sfx_key)
                    combined.append(sub)
            return combined
        else:
            return self._detect_subtitles_for_video_single(video_path, verbose=verbose)

    def _pick_preferred_subtitle(self, detected_subs):
        if not detected_subs:
            return None
        for sub in detected_subs:
            if not sub.get("path", "").startswith("embedded:") and sub.get("suffix", "") == "":
                return sub
        for sub in detected_subs:
            if not sub.get("path", "").startswith("embedded:"):
                return sub
        return detected_subs[0]

    def detect_subtitle_for_selected(self):
        selected_indices = self.job_listbox.curselection()
        if not selected_indices:
            return
        updated = 0
        for index in selected_indices:
            job = self.processing_jobs[index]
            detected_subs = self._detect_subtitles_for_video(job["video_path"])
            preferred = self._pick_preferred_subtitle(detected_subs)
            if preferred:
                self._apply_subtitle_to_job(index, preferred["path"], preferred["display_tag"])
                updated += 1
        if updated == 0:
            messagebox.showinfo("No Subtitles Found",
                                "No matching subtitles were detected for the selected job(s).")
        else:
            if len(selected_indices) == 1:
                self._suppress_subtitle_path_trace = True
                self.subtitle_path_var.set(
                    self.processing_jobs[selected_indices[0]].get("subtitle_path") or "")
                self._suppress_subtitle_path_trace = False
            self.update_status(f"Detected subtitles for {updated} job(s).")

    def _toggle_bitrate_override(self):
        is_override = self.override_bitrate_var.get()
        self.manual_bitrate_entry.config(state="normal" if is_override else "disabled")
        if not is_override:
            self._update_bitrate_display()
        self._update_selected_jobs("override_bitrate", "manual_bitrate")

    def _toggle_blank_end_options(self):
        if hasattr(self, 'blank_end_dur_entry'):
            state = "normal" if self.add_blank_end_var.get() else "disabled"
            self.blank_end_dur_entry.config(state=state)

    def _update_bitrate_display(self):
        if self.override_bitrate_var.get():
            return
        selected_indices = self.job_listbox.curselection()
        ref_job = self.processing_jobs[selected_indices[0]] if selected_indices else (
            self.processing_jobs[0] if self.processing_jobs else None)
        if ref_job:
            info = get_video_info(ref_job['video_path'])
            bitrate = get_bitrate(self.resolution_var.get(), info["framerate"],
                                  self.output_format_var.get() == 'hdr',
                                  source_height=info["height"], source_width=info["width"])
            self.manual_bitrate_var.set(str(bitrate))

    def _get_allowed_codecs(self):
        fmt = self.output_format_var.get()
        if fmt == "dolby_vision":
            return ["hevc"]
        if fmt == "hdr":
            return ["hevc", "av1"]
        return ["h264", "hevc", "av1"]

    def _update_codec_options(self, show_message=True):
        allowed = self._get_allowed_codecs()
        if hasattr(self, "video_codec_combo"):
            self.video_codec_combo.config(values=allowed)
        current = self.video_codec_var.get()
        if current not in allowed:
            new_codec = allowed[0]
            self.video_codec_var.set(new_codec)
            if show_message:
                messagebox.showinfo("Codec Updated",
                                    f"HDR output requires HEVC or AV1.\nCodec set to '{new_codec}'.")
        self._update_chroma_options()

    def _on_output_format_change(self):
        if self.output_format_var.get() == "hdr":
            if not self.hdr_lut_file_var.get():
                self.hdr_lut_file_var.set(DEFAULT_HDR_LUT_PATH)
        elif self.output_format_var.get() == "sdr":
            if not self.lut_file_var.get():
                self.lut_file_var.set(DEFAULT_LUT_PATH)
        self._update_codec_options(show_message=True)
        self._update_color_preset_options()
        self._update_selected_jobs("output_format", "video_codec",
                                   "color_preset_sdr", "color_preset_hdr")
        self._update_bitrate_display()
        if self.output_format_var.get() == "dolby_vision":
            self._populate_dovi_mastering_combo()
        self._toggle_hdr_metadata_visibility()
        self._sync_hdr_embed_lut_ui()
        self._sync_hdr_to_sdr_lut_ui()

    def _browse_hybrid_file(self, position):
        ext_str = ";".join([f"*{ext}" for ext in SUPPORTED_VIDEO_EXTS])
        source_label = "Video 1" if position == "top" else "Video 2"
        file_path = filedialog.askopenfilename(title=f"Select {source_label}",
                                               filetypes=[("Video Files", ext_str),
                                                          ("All Files", "*.*")])
        if file_path:
            if position == 'top':
                self.hybrid_top_path_var.set(file_path)
            else:
                self.hybrid_bottom_path_var.set(file_path)

    def _toggle_orientation_options(self):
        orientation = self.orientation_var.get()
        current_alignment = self.subtitle_alignment_var.get()
        if orientation in ["horizontal", "vertical"]:
            self.orientation_var.set("horizontal + vertical")
            if orientation == "vertical":
                self.merged_aspect_var.set(self.vertical_aspect_var.get() or DEFAULT_VERTICAL_ASPECT)
            else:
                self.merged_aspect_var.set(self.horizontal_aspect_var.get() or DEFAULT_HORIZONTAL_ASPECT)
            orientation = "horizontal + vertical"
        if orientation in ["hybrid (stacked)", "hybrid-duo (dual source)"]:
            if current_alignment != "seam":
                self.last_standard_alignment.set(current_alignment)
                self.subtitle_alignment_var.set("seam")
            self.seam_align_rb.config(state="normal")
            self.seam_h_entry.config(state="normal")
            self.seam_v_entry.config(state="normal")
            if hasattr(self, 'title_seam_align_rb'):
                self.title_seam_align_rb.config(state="normal")
                self.title_seam_h_entry.config(state="normal")
                self.title_seam_v_entry.config(state="normal")
        else:
            if current_alignment == "seam":
                self.subtitle_alignment_var.set(self.last_standard_alignment.get())
            self.seam_align_rb.config(state="disabled")
            self.seam_h_entry.config(state="disabled")
            self.seam_v_entry.config(state="disabled")
            if hasattr(self, 'title_seam_align_rb'):
                if self.title_alignment_var.get() == "seam":
                    self.title_alignment_var.set("top")
                self.title_seam_align_rb.config(state="disabled")
                self.title_seam_h_entry.config(state="disabled")
                self.title_seam_v_entry.config(state="disabled")
        self.aspect_ratio_frame.pack_forget()
        self.aspect_columns_frame.pack_forget()
        self.horizontal_rb_frame.pack_forget()
        self.vertical_rb_frame.pack_forget()
        if hasattr(self, 'auto_rb_frame'):
            self.auto_rb_frame.pack_forget()
        self.hybrid_frame.pack_forget()
        if orientation == "horizontal + vertical":
            self.aspect_ratio_frame.config(text="Aspect Ratios (H & V)")
            self.aspect_columns_frame.pack(fill="x")
            self.horizontal_rb_frame.pack(side=tk.LEFT, fill="both", expand=True, padx=(0, 10))
            self.vertical_rb_frame.pack(side=tk.LEFT, fill="both", expand=True)
            self.aspect_ratio_frame.pack(fill=tk.X, pady=5)
        elif orientation in ["hybrid (stacked)", "hybrid-duo (dual source)"]:
            self.aspect_ratio_frame.config(text="Canvas Aspect Ratio (Overall)")
            self.aspect_columns_frame.pack(fill="x")
            self.horizontal_rb_frame.pack(side=tk.LEFT, fill="both", expand=True, padx=(0, 10))
            self.vertical_rb_frame.pack(side=tk.LEFT, fill="both", expand=True, padx=(0, 10))
            if hasattr(self, 'auto_rb_frame'):
                self.auto_rb_frame.pack(side=tk.LEFT, fill="both", expand=True)
            self.aspect_ratio_frame.pack(fill=tk.X, pady=5)
            self.hybrid_frame.pack(fill=tk.X, pady=5)
            self._update_hybrid_ui_labels()
        elif orientation == "original":
            self.aspect_ratio_frame.config(text="Aspect Ratio (Original – unchanged)")
            self.aspect_ratio_frame.pack(fill=tk.X, pady=5)
        if orientation == "hybrid-duo (dual source)":
            if hasattr(self, 'top_file_frame'):
                self._set_widget_state_recursive(self.top_file_frame, "normal")
            if hasattr(self, 'bot_file_frame'):
                self._set_widget_state_recursive(self.bot_file_frame, "normal")
        elif orientation == "hybrid (stacked)":
            if hasattr(self, 'top_file_frame'):
                self._set_widget_state_recursive(self.top_file_frame, "disabled")
            if hasattr(self, 'bot_file_frame'):
                self._set_widget_state_recursive(self.bot_file_frame, "disabled")
        self._update_selected_jobs("orientation", "subtitle_alignment", "burn_subtitles")

    def _resolve_to_top_sibling(self, video_path, triggers=None):
        if not video_path:
            return video_path
        base, ext = os.path.splitext(video_path)
        _, suffixes_top, bot_to_top = self._get_duo_pair_rules(triggers)
        for s in suffixes_top:
            if base.endswith(s):
                return video_path
        for s, paired_suffix in bot_to_top.items():
            if base.endswith(s):
                prefix = base[:-len(s)]
                pair_candidates = [paired_suffix] + [t for t in suffixes_top if t != paired_suffix]
                for st in pair_candidates:
                    candidate = prefix + st + ext
                    if os.path.exists(candidate):
                        return candidate
                return prefix + paired_suffix + ext
        return video_path

    def _aspect_to_orientation(self, aspect_str, fallback="horizontal"):
        if not aspect_str or str(aspect_str).lower() == "auto":
            return fallback
        try:
            num, den = map(int, str(aspect_str).split(":"))
            return "horizontal" if num >= den else "vertical"
        except Exception:
            return fallback

    def _resolve_orientation(self, options, requested_orientation):
        if requested_orientation == "horizontal + vertical":
            merged_aspect = options.get("merged_aspect",
                                        options.get("horizontal_aspect", DEFAULT_HORIZONTAL_ASPECT))
            return self._aspect_to_orientation(merged_aspect, fallback="horizontal")
        return requested_orientation

    def _resolve_hybrid_layout(self, options):
        layout = options.get("hybrid_layout", DEFAULT_HYBRID_LAYOUT)
        if layout in ["stacked", "side_by_side"]:
            return layout
        aspect = options.get("merged_aspect", "9:16")
        if not aspect or str(aspect).lower() == "auto":
            return "stacked"
        orient = self._aspect_to_orientation(aspect, fallback="vertical")
        return "side_by_side" if orient == "horizontal" else "stacked"

    @staticmethod
    def _resolve_adaptive_span(total, size_a, size_b, is_a_adaptive, is_b_adaptive):
        """Split a fixed canvas span between two blocks when at least one is adaptive."""
        if is_a_adaptive and is_b_adaptive:
            out_a = (total // 2 // 2) * 2
            out_b = total - out_a
        elif is_a_adaptive:
            out_b = max(2, min(total - 2, size_b))
            out_a = total - out_b
        else:
            out_a = max(2, min(total - 2, size_a))
            out_b = total - out_a
        return out_a, out_b

    def _compute_hybrid_layout(self, options, info_top, info_bot, orientation,
                                 target_w, target_h, verbose=False):
        """Single source of truth for hybrid block dims, composite pad
        placement, and the seam position between the two blocks.

        Returns a dict:
            layout      : "stacked" | "side_by_side"
            top_w, top_h: top (or left) block dims
            bot_w, bot_h: bottom (or right) block dims
            pad_x, pad_y: composite pad offsets (0 when not padding)
            pad_color   : composite pad color
            cp_filter   : FFmpeg pad= filter string, "" when none
            canvas_w,
            canvas_h    : final canvas dims (may differ from target_w/h
                          when merged_aspect == "auto")
            seam_x,
            seam_y      : pixel where the two blocks meet (for the
                          subtitle "seam" anchor)
            auto        : True when merged_aspect == "auto"
            fell_back   : True when composite pad was requested but the
                          natural stack exceeded the canvas
        """
        eff_layout = self._resolve_hybrid_layout(options)
        merged_raw = str(options.get("merged_aspect", "")).lower()
        is_auto = (merged_raw == "auto")

        cp_on = bool(options.get("hybrid_composite_pad", False))
        cp_color = options.get("hybrid_composite_pad_color", "#000000")
        cp_anchor = str(options.get("hybrid_composite_pad_anchor", "center")).lower()
        # v8.49: composite offsets are fractions of the canvas
        # dimension, not pixels. 0.1 = shift by 10% of canvas width
        # (SBS) or height (stacked). This keeps the on-screen
        # position resolution-independent. Values are still clamped
        # to the available pad range.
        try:
            cp_off_x_frac = float(options.get("hybrid_composite_offset_x", "0") or "0")
        except Exception:
            cp_off_x_frac = 0.0
        try:
            cp_off_y_frac = float(options.get("hybrid_composite_offset_y", "0") or "0")
        except Exception:
            cp_off_y_frac = 0.0
        # Units selector: "frac" (default) or "px".
        _off_units = str(options.get(
            "hybrid_composite_offset_units",
            DEFAULT_HYBRID_COMPOSITE_OFFSET_UNITS)).lower()
        # Legacy-value guard (fraction mode only): values with
        # |v| > 1.5 were almost certainly set in the old pixel
        # scheme. Warn once per job and treat them as fractions
        # anyway (they will clamp).
        if _off_units != "px" and (
                abs(cp_off_x_frac) > 1.5 or abs(cp_off_y_frac) > 1.5):
            print(f"[INFO] Composite offset values look legacy ")
            print(f"       (X={cp_off_x_frac}, Y={cp_off_y_frac}). Treating "
                  f"them as fractions; they will clamp to the pad range. "
                  f"Reset to fractions in [-1.0, 1.0] for meaningful "
                  f"positioning.")
        if _off_units == "px":
            _res_scale = compute_resolution_scale_factor(target_w, target_h, options)
            cp_off_x = int(round(cp_off_x_frac * _res_scale))
            cp_off_y = int(round(cp_off_y_frac * _res_scale))
        else:
            cp_off_x = int(round(cp_off_x_frac * target_w))
            cp_off_y = int(round(cp_off_y_frac * target_h))

        result = {
            "layout": eff_layout,
            "top_w": 0, "top_h": 0,
            "bot_w": 0, "bot_h": 0,
            "pad_x": 0, "pad_y": 0,
            "pad_color": cp_color,
            "cp_filter": "",
            "canvas_w": target_w, "canvas_h": target_h,
            "seam_x": 0, "seam_y": 0,
            "auto": is_auto,
            "fell_back": False,
        }

        # Bottom-block source info: the second file for hybrid-duo,
        # the same file for hybrid-stacked.
        if orientation == "hybrid-duo (dual source)" and info_bot is not None:
            info_other = info_bot
        else:
            info_other = info_top

        if eff_layout == "side_by_side":
            left_aspect = options.get('hybrid_top_aspect')
            right_aspect = options.get('hybrid_bottom_aspect')
            is_left_adaptive = str(left_aspect).lower() == "adaptive"
            is_right_adaptive = str(right_aspect).lower() == "adaptive"
            num_l, den_l = self._resolve_aspect_ratio(left_aspect, info_top, '16:9')
            left_w = (int(target_h * num_l / den_l) // 2) * 2
            num_r, den_r = self._resolve_aspect_ratio(right_aspect, info_other, '16:9')
            right_w = (int(target_h * num_r / den_r) // 2) * 2
            if is_auto:
                # Under "auto" the canvas follows the content, so there is
                # no leftover to fill -- "adaptive" == "original".
                canvas_w = left_w + right_w
                if cp_on and verbose:
                    print("[INFO] Composite padding is a no-op when merged "
                          "aspect is \"auto\" (canvas fits content).")
                result.update({
                    "top_w": left_w, "top_h": target_h,
                    "bot_w": right_w, "bot_h": target_h,
                    "canvas_w": canvas_w, "canvas_h": target_h,
                    "seam_x": left_w, "seam_y": target_h // 2,
                })
                return result
            if is_left_adaptive or is_right_adaptive:
                left_w, right_w = self._resolve_adaptive_span(
                    target_w, left_w, right_w, is_left_adaptive, is_right_adaptive)
                if verbose:
                    print(f"[INFO] Adaptive SBS block(s) resolved under fixed "
                          f"canvas {target_w}x{target_h}: left={left_w}, "
                          f"right={right_w} "
                          f"(left_adaptive={is_left_adaptive}, "
                          f"right_adaptive={is_right_adaptive}).")
                result.update({
                    "top_w": left_w, "top_h": target_h,
                    "bot_w": right_w, "bot_h": target_h,
                    "canvas_w": target_w, "canvas_h": target_h,
                    "seam_x": left_w, "seam_y": target_h // 2,
                })
                return result
            if cp_on:
                natural_w = left_w + right_w
                if natural_w <= target_w:
                    pad_total = target_w - natural_w
                    if cp_anchor == "start":
                        base_left = 0
                    elif cp_anchor == "end":
                        base_left = (pad_total // 2) * 2
                    else:
                        base_left = ((pad_total // 2) // 2) * 2
                    pad_left = max(0, min(pad_total, base_left + cp_off_x))
                    pad_left = (pad_left // 2) * 2
                    result.update({
                        "top_w": left_w, "top_h": target_h,
                        "bot_w": right_w, "bot_h": target_h,
                        "pad_x": pad_left, "pad_y": 0,
                        "cp_filter": f"pad={target_w}:{target_h}:{pad_left}:0:{cp_color}",
                        "canvas_w": target_w, "canvas_h": target_h,
                        "seam_x": pad_left + left_w, "seam_y": target_h // 2,
                    })
                    if verbose:
                        print(f"[INFO] Composite pad (SBS): left={left_w}, right={right_w}, "
                              f"canvas_w={target_w}, pad_left={pad_left}, "
                              f"anchor={cp_anchor}")
                    return result
                if verbose:
                    print(f"[INFO] Composite pad requested but natural width "
                          f"{natural_w} exceeds canvas width {target_w}; "
                          f"falling back to block-absorb for this job.")
                result["fell_back"] = True
                right_w = max(2, target_w - left_w)
                if left_w >= target_w:
                    left_w = (target_w // 4) * 2
                    right_w = target_w - left_w
            else:
                right_w = max(2, target_w - left_w)
                if left_w >= target_w:
                    left_w = (target_w // 4) * 2
                    right_w = target_w - left_w
            result.update({
                "top_w": left_w, "top_h": target_h,
                "bot_w": right_w, "bot_h": target_h,
                "canvas_w": target_w, "canvas_h": target_h,
                "seam_x": left_w, "seam_y": target_h // 2,
            })
            return result

        # stacked
        top_aspect = options.get('hybrid_top_aspect')
        bot_aspect = options.get('hybrid_bottom_aspect')
        is_top_adaptive = str(top_aspect).lower() == "adaptive"
        is_bot_adaptive = str(bot_aspect).lower() == "adaptive"
        num_t, den_t = self._resolve_aspect_ratio(top_aspect, info_top, '16:9')
        top_h = (int(target_w * den_t / num_t) // 2) * 2
        num_b, den_b = self._resolve_aspect_ratio(bot_aspect, info_other, '4:5')
        bot_h = (int(target_w * den_b / num_b) // 2) * 2
        if is_auto:
            canvas_h = top_h + bot_h
            if cp_on and verbose:
                print("[INFO] Composite padding is a no-op when merged "
                      "aspect is \"auto\" (canvas fits content).")
            result.update({
                "top_w": target_w, "top_h": top_h,
                "bot_w": target_w, "bot_h": bot_h,
                "canvas_w": target_w, "canvas_h": canvas_h,
                "seam_x": target_w // 2, "seam_y": top_h,
            })
            return result
        if is_top_adaptive or is_bot_adaptive:
            top_h, bot_h = self._resolve_adaptive_span(
                target_h, top_h, bot_h, is_top_adaptive, is_bot_adaptive)
            if verbose:
                print(f"[INFO] Adaptive stacked block(s) resolved under "
                      f"fixed canvas {target_w}x{target_h}: top={top_h}, "
                      f"bot={bot_h} "
                      f"(top_adaptive={is_top_adaptive}, "
                      f"bot_adaptive={is_bot_adaptive}).")
            result.update({
                "top_w": target_w, "top_h": top_h,
                "bot_w": target_w, "bot_h": bot_h,
                "canvas_w": target_w, "canvas_h": target_h,
                "seam_x": target_w // 2, "seam_y": top_h,
            })
            return result
        if cp_on:
            natural_h = top_h + bot_h
            if natural_h <= target_h:
                pad_total = target_h - natural_h
                if cp_anchor == "start":
                    base_top = 0
                elif cp_anchor == "end":
                    base_top = (pad_total // 2) * 2
                else:
                    base_top = ((pad_total // 2) // 2) * 2
                pad_top = max(0, min(pad_total, base_top + cp_off_y))
                pad_top = (pad_top // 2) * 2
                result.update({
                    "top_w": target_w, "top_h": top_h,
                    "bot_w": target_w, "bot_h": bot_h,
                    "pad_x": 0, "pad_y": pad_top,
                    "cp_filter": f"pad={target_w}:{target_h}:0:{pad_top}:{cp_color}",
                    "canvas_w": target_w, "canvas_h": target_h,
                    "seam_x": target_w // 2, "seam_y": pad_top + top_h,
                })
                if verbose:
                    print(f"[INFO] Composite pad (stacked): top={top_h}, bot={bot_h}, "
                          f"canvas_h={target_h}, pad_top={pad_top}, "
                          f"anchor={cp_anchor}")
                return result
            if verbose:
                print(f"[INFO] Composite pad requested but natural height "
                      f"{natural_h} exceeds canvas height {target_h}; "
                      f"falling back to block-absorb for this job.")
            result["fell_back"] = True
            bot_h = max(2, target_h - top_h)
            if top_h >= target_h:
                top_h = (target_h // 4) * 2
                bot_h = target_h - top_h
        else:
            bot_h = max(2, target_h - top_h)
            if top_h >= target_h:
                top_h = (target_h // 4) * 2
                bot_h = target_h - top_h
        result.update({
            "top_w": target_w, "top_h": top_h,
            "bot_w": target_w, "bot_h": bot_h,
            "canvas_w": target_w, "canvas_h": target_h,
            "seam_x": target_w // 2, "seam_y": top_h,
        })
        return result

    def _build_hybrid_aspect_row(self, parent_frame, block):
        """Build Aspect Ratio radio buttons (including CinemaScope and Custom entry) for a hybrid block."""
        choice_var = self.hybrid_top_aspect_choice_var if block == "top" else self.hybrid_bottom_aspect_choice_var
        custom_var = self.hybrid_top_custom_aspect_var if block == "top" else self.hybrid_bottom_custom_aspect_var
        row = ttk.Frame(parent_frame)
        row.pack(fill=tk.X)
        ttk.Label(row, text="Aspect:").pack(side=tk.LEFT, padx=(0, 5))
        for label, val in HYBRID_ASPECT_PRESETS:
            rb = ttk.Radiobutton(
                row, text=label, variable=choice_var, value=val,
                command=lambda b=block, v=val: self._on_hybrid_aspect_preset_select(b, v),
            )
            rb.pack(side=tk.LEFT, padx=1)
            if val == "2.39:1":
                ToolTip(rb, "CinemaScope (2.39:1)")
            elif val == "adaptive":
                ToolTip(rb,
                        "Adaptive: this block fills the leftover space in the canvas "
                        "after the other block (if fixed) takes its natural size, so "
                        "the composite matches the requested canvas aspect ratio.\n"
                        "If BOTH blocks are adaptive, the canvas is split 50/50.\n"
                        "Falls back to the source aspect ratio when the canvas is "
                        "\"Auto\" (no fixed canvas to fill).")
        custom_rb = ttk.Radiobutton(
            row, text="Custom:", variable=choice_var, value="custom",
            command=lambda b=block: self._on_hybrid_aspect_custom_select(b),
        )
        custom_rb.pack(side=tk.LEFT, padx=(4, 2))
        custom_entry = ttk.Entry(row, textvariable=custom_var, width=8)
        custom_entry.pack(side=tk.LEFT, padx=(0, 2))
        ToolTip(custom_entry, "Custom aspect ratio (e.g. 2.35:1, 21:9, 1.85:1, or 2.39)")
        custom_entry.bind("<FocusIn>", lambda _e, b=block: self._on_hybrid_aspect_custom_select(b))
        custom_entry.bind("<KeyRelease>", lambda _e, b=block: self._on_hybrid_custom_aspect_edit(b))
        custom_entry.bind("<FocusOut>", lambda _e, b=block: self._on_hybrid_custom_aspect_edit(b))
        if block == "top":
            self.hybrid_top_custom_aspect_entry = custom_entry
        else:
            self.hybrid_bottom_custom_aspect_entry = custom_entry

    def _on_hybrid_aspect_preset_select(self, block, val):
        """Select a built-in aspect ratio preset for the Top/Left or Bottom/Right block."""
        aspect_var = self.hybrid_top_aspect_var if block == "top" else self.hybrid_bottom_aspect_var
        aspect_var.set(val)
        self._on_hybrid_aspect_change(block)

    def _on_hybrid_aspect_custom_select(self, block):
        """Select the Custom aspect ratio radio button and apply the custom entry text."""
        choice_var = self.hybrid_top_aspect_choice_var if block == "top" else self.hybrid_bottom_aspect_choice_var
        custom_var = self.hybrid_top_custom_aspect_var if block == "top" else self.hybrid_bottom_custom_aspect_var
        aspect_var = self.hybrid_top_aspect_var if block == "top" else self.hybrid_bottom_aspect_var
        choice_var.set("custom")
        val = custom_var.get().strip()
        if not val:
            val = "2.35:1"
            custom_var.set(val)
        if aspect_var.get() != val:
            aspect_var.set(val)
            self._on_hybrid_aspect_change(block)

    def _on_hybrid_custom_aspect_edit(self, block):
        """Update the canonical aspect var when editing the Custom aspect ratio entry."""
        choice_var = self.hybrid_top_aspect_choice_var if block == "top" else self.hybrid_bottom_aspect_choice_var
        custom_var = self.hybrid_top_custom_aspect_var if block == "top" else self.hybrid_bottom_custom_aspect_var
        aspect_var = self.hybrid_top_aspect_var if block == "top" else self.hybrid_bottom_aspect_var
        choice_var.set("custom")
        val = custom_var.get().strip()
        if val and aspect_var.get() != val:
            aspect_var.set(val)
            self._on_hybrid_aspect_change(block)

    def _sync_hybrid_aspect_ui(self, block=None):
        """Sync the preset/custom radio choice and custom entry from hybrid_*_aspect_var."""
        blocks = ("top", "bottom") if block is None else (block,)
        for b in blocks:
            aspect_var = self.hybrid_top_aspect_var if b == "top" else self.hybrid_bottom_aspect_var
            choice_var = self.hybrid_top_aspect_choice_var if b == "top" else self.hybrid_bottom_aspect_choice_var
            custom_var = self.hybrid_top_custom_aspect_var if b == "top" else self.hybrid_bottom_custom_aspect_var
            val = (aspect_var.get() or "").strip()
            if not val:
                val = "16:9" if b == "top" else "4:5"
                aspect_var.set(val)
            if val in HYBRID_ASPECT_PRESET_VALUES:
                choice_var.set(val)
            else:
                choice_var.set("custom")
                custom_var.set(val)

    def _on_hybrid_aspect_change(self, block):
        """Handle changes to Top or Bottom hybrid video aspect ratio radio buttons."""
        key = "hybrid_top_aspect" if block == "top" else "hybrid_bottom_aspect"
        self._update_selected_jobs(key)
        self._update_hybrid_block_states()
        self._update_hybrid_ui_labels()

    def _update_hybrid_block_states(self):
        """Enable/disable per-block settings based on the current mode."""
        for prefix in ("top", "bottom"):
            mode_var = getattr(self, f"hybrid_{prefix}_mode_var", None)
            if mode_var is None:
                continue
            off_x_entry = getattr(self, f"hybrid_{prefix}_off_x_entry", None)
            off_y_entry = getattr(self, f"hybrid_{prefix}_off_y_entry", None)
            zoom_entry = getattr(self, f"hybrid_{prefix}_zoom_entry", None)
            pad_btn = getattr(self, f"hybrid_{prefix}_pad_btn", None)
            if not all([off_x_entry, off_y_entry, zoom_entry, pad_btn]):
                continue
            mode = mode_var.get()
            if mode == "stretch":
                off_x_entry.config(state="disabled")
                off_y_entry.config(state="disabled")
                zoom_entry.config(state="disabled")
                pad_btn.config(state="disabled")
            elif mode == "pad":
                off_x_entry.config(state="normal")
                off_y_entry.config(state="normal")
                zoom_entry.config(state="disabled")
                pad_btn.config(state="normal")
            elif mode == "crop":
                off_x_entry.config(state="normal")
                off_y_entry.config(state="normal")
                zoom_entry.config(state="normal")
                pad_btn.config(state="disabled")
            else:  # smart
                off_x_entry.config(state="normal")
                off_y_entry.config(state="normal")
                zoom_entry.config(state="normal")
                pad_btn.config(state="normal")
        # Composite pad controls: enabled only when the checkbox is on.
        _pad_var = getattr(self, "hybrid_composite_pad_var", None)
        if _pad_var is None:
            return
        _state = "normal" if _pad_var.get() else "disabled"
        for _wn in ("composite_anchor_start_rb",
                    "composite_anchor_center_rb",
                    "composite_anchor_end_rb",
                    "composite_pad_btn",
                    "composite_off_x_entry",
                    "composite_off_y_entry",
                    "composite_units_frac_rb",
                    "composite_units_px_rb"):
            _w = getattr(self, _wn, None)
            if _w is not None:
                try:
                    _w.config(state=_state)
                except Exception:
                    pass

    def _update_hybrid_ui_labels(self):
        if not hasattr(self, 'top_video_frame') or not hasattr(self, 'bottom_video_frame'):
            return
        layout_mode = self.hybrid_layout_var.get() if hasattr(self, 'hybrid_layout_var') else "auto"
        aspect = self.merged_aspect_var.get() if hasattr(self, 'merged_aspect_var') else "9:16"
        opts = {"hybrid_layout": layout_mode, "merged_aspect": aspect}
        eff_layout = self._resolve_hybrid_layout(opts)
        if eff_layout == "side_by_side":
            first, second = "Left", "Right"
        else:
            first, second = "Top", "Bottom"
        self.top_video_frame.config(text=f"{first} Position")
        self.bottom_video_frame.config(text=f"{second} Position")
        is_duo = self.orientation_var.get() == "hybrid-duo (dual source)"
        if hasattr(self, "hybrid_swap_sources_cb"):
            self.hybrid_swap_sources_cb.config(state="normal" if is_duo else "disabled")
        if hasattr(self, "hybrid_routing_label"):
            swapped = is_duo and self.hybrid_swap_sources_var.get()
            routing = (f"{first}: Video {2 if swapped else 1} · "
                       f"{second}: Video {1 if swapped else 2}")
            self.hybrid_routing_label.config(
                text=routing if is_duo else "Both positions use the same video")
        # Anchor labels differ by layout.
        if hasattr(self, "composite_anchor_start_rb"):
            if eff_layout == "side_by_side":
                self.composite_anchor_start_rb.config(text="Left")
                self.composite_anchor_center_rb.config(text="Center")
                self.composite_anchor_end_rb.config(text="Right")
            else:
                self.composite_anchor_start_rb.config(text="Top")
                self.composite_anchor_center_rb.config(text="Center")
                self.composite_anchor_end_rb.config(text="Bottom")

    def _update_composite_offset_labels(self):
        """Update the Composite Off X / Y label suffixes to reflect
        the active unit mode (frac or px). Called on setup and when
        the units radio changes."""
        _units = getattr(self, "hybrid_composite_offset_units_var", None)
        if _units is None:
            return
        sfx = "px" if _units.get() == "px" else "frac"
        _lx = getattr(self, "composite_off_x_label", None)
        if _lx is not None:
            _lx.config(text=f"Composite Off X ({sfx}):")
        _ly = getattr(self, "composite_off_y_label", None)
        if _ly is not None:
            _ly.config(text=f"Composite Off Y ({sfx}):")

    def _update_video_offset_labels(self):
        """Update the X-Off / Y-Off label suffixes to reflect the
        active unit mode (frac or px)."""
        _units = getattr(self, "video_offset_units_var", None)
        if _units is None:
            return
        sfx = "frac" if _units.get() == "frac" else "px"
        _lx = getattr(self, "video_off_x_label", None)
        if _lx is not None:
            _lx.config(text=f"X-Off ({sfx}):")
        _ly = getattr(self, "video_off_y_label", None)
        if _ly is not None:
            _ly.config(text=f"Y-Off ({sfx}):")

    def _on_merged_aspect_change(self, aspect_value):
        self.merged_aspect_var.set(aspect_value)
        if aspect_value != "auto":
            if self._aspect_to_orientation(aspect_value) == "vertical":
                self.vertical_aspect_var.set(aspect_value)
            else:
                self.horizontal_aspect_var.set(aspect_value)
        self._update_hybrid_ui_labels()
        self._update_selected_jobs("merged_aspect", "horizontal_aspect", "vertical_aspect")

    def _toggle_upscale_options(self):
        if self.aspect_ambient_var.get() and self.pixelate_saturation_var.get() == "0.6":
            self.pixelate_saturation_var.set("1.5")
        pixelate_state = "normal" if self.aspect_pixelate_var.get() else "disabled"
        self.pixelate_multiplier_entry.config(state=pixelate_state)
        shared_state = "normal" if (self.aspect_pixelate_var.get() or self.aspect_blur_var.get() or
                                    self.aspect_ambient_var.get()) else "disabled"
        self.pixelate_brightness_entry.config(state=shared_state)
        self.pixelate_saturation_entry.config(state=shared_state)
        blur_state = "normal" if (self.aspect_blur_var.get() or self.aspect_ambient_var.get()) else "disabled"
        self.blur_sigma_entry.config(state=blur_state)
        self.blur_steps_entry.config(state=blur_state)
        ambient_state = "normal" if self.aspect_ambient_var.get() else "disabled"
        self.ambient_spread_entry.config(state=ambient_state)
        self._update_selected_jobs("aspect_mode", "aspect_blur", "aspect_pixelate", "aspect_ambient")

    def _on_ngx_vsr_quality_selected(self, event=None):
        """Store the bare number behind the descriptive NGX VSR label.

        The dropdown shows "3 (High - recommended balance)" so the user
        can see what each level means, but the option that presets, job
        hashes, and `--vpp-resize ngx,vsr-quality=` consume must remain
        the bare "1".."4".

        v8.59 FIX: this writes the number to the variable and then sets
        the combo text to the matching label *directly*, instead of
        round-tripping through the variable again. The old version called
        _sync_ngx_quality_display(), which momentarily wrote the label
        back into the very variable this readonly combobox reads from --
        a feedback loop on the widget's own source that could leave the
        list showing nothing.
        """
        shown = str(self.nvenc_ngx_vsr_quality_var.get() or "").strip()
        chosen = None
        for value in STAGE_UPSCALE_LEVELS["ngx-vsr"]:
            if NGX_VSR_LEVEL_LABELS.get(value) == shown or value == shown:
                chosen = value
                break
        if chosen is None:
            # Unknown text (should not happen with state="readonly"):
            # fall back to the stored default so the option stays valid.
            chosen = DEFAULT_NVENC_NGX_VSR_QUALITY
        # NOTE: the values list is deliberately NOT reconfigured here.
        # Re-setting a readonly combobox's values during its own selection
        # handler is one of the ways Tk ends up blanking the entry; the
        # list is managed by _update_multi_stage_options() instead.
        if self.nvenc_ngx_vsr_quality_var.get() != chosen:
            self.nvenc_ngx_vsr_quality_var.set(chosen)
        _label = NGX_VSR_LEVEL_LABELS.get(chosen, chosen)
        if hasattr(self, "ngx_vsr_quality_combo") and self.ngx_vsr_quality_combo.get() != _label:
            self.ngx_vsr_quality_combo.set(_label)
        # Re-assert after Tk finishes its own selection handling.
        self._schedule_combo_label_sync()

    def _sync_ngx_quality_display(self, reassert=True):
        """Show the descriptive label for the stored NGX VSR quality.

        v8.59 FIX: sets the combobox text directly and never writes the
        label back into the variable the combobox reads from. The option
        variable always holds the bare number, and the combo always shows
        the matching label; both are driven independently so neither can
        stomp on the other over repeated selections.
        """
        if not hasattr(self, "ngx_vsr_quality_combo"):
            return
        raw = str(self.nvenc_ngx_vsr_quality_var.get() or "").strip()
        # Tolerate a descriptive label arriving from a preset saved while
        # the display mapping was still able to leak into the option.
        if raw not in NGX_VSR_LEVEL_LABELS:
            raw = stage_level_from_display(raw, "ngx-vsr")
            if raw == STAGE_UPSCALE_INHERIT or raw not in NGX_VSR_LEVEL_LABELS:
                raw = DEFAULT_NVENC_NGX_VSR_QUALITY
            if self.nvenc_ngx_vsr_quality_var.get() != raw:
                self.nvenc_ngx_vsr_quality_var.set(raw)
        label = NGX_VSR_LEVEL_LABELS.get(raw) or raw
        if self.ngx_vsr_quality_combo.get() != label:
            self.ngx_vsr_quality_combo.set(label)
        if reassert:
            self._schedule_combo_label_sync()

    def _on_stage_level_selected(self, algo_var, level_var, level_combo):
        """Store the bare level number behind a descriptive stage label.

        Shares stage_level_from_display() with the GUI builder so the
        two can never disagree about which text maps to which value.
        """
        selected = self._current_stage_selection(algo_var)
        raw = stage_level_from_display(level_combo.get(), selected)
        if level_var.get() != raw:
            level_var.set(raw)

    def _on_superres_mode_selected(self, event=None):
        """Store the bare SuperRes mode behind its descriptive label.

        Mirrors _on_ngx_vsr_quality_selected(): the widget shows
        "0 (Quality-priority)" / "1 (Performance-priority)" while the
        option that presets, the job hash and `superres-mode=` consume
        stays the bare "0"/"1". The list is re-asserted so the dropdown
        survives repeated selections, and the label is applied to the
        combo text directly rather than through the variable.
        """
        shown = str(self.nvenc_superres_mode_var.get() or "").strip()
        chosen = None
        for value in STAGE_UPSCALE_LEVELS["nvvfx-superres"]:
            if NVVFX_SUPERRES_MODE_LABELS.get(value) == shown or value == shown:
                chosen = value
                break
        if chosen is None:
            chosen = DEFAULT_NVENC_SUPERRES_MODE
        # As in _on_ngx_vsr_quality_selected(): the values list is managed
        # by _update_multi_stage_options(), never re-set from inside the
        # widget's own selection handler.
        if self.nvenc_superres_mode_var.get() != chosen:
            self.nvenc_superres_mode_var.set(chosen)
        label = NVVFX_SUPERRES_MODE_LABELS.get(chosen, chosen)
        if hasattr(self, "superres_mode_combo") and self.superres_mode_combo.get() != label:
            self.superres_mode_combo.set(label)
        # Re-assert after Tk has finished its own selection handling, so
        # the label cannot be left blank by the widget's internal update.
        self._schedule_combo_label_sync()

    def _start_combo_label_watch(self):
        """Arm the idle-time label re-assert for the labelled comboboxes.

        Called once at the end of GUI construction. From then on every
        call to _update_multi_stage_options(), the mode/quality selection
        handlers, and the display syncs schedules a single idle re-assert,
        which is what guarantees the descriptive text is always shown
        instead of being blanked by a Tk-internal update.
        """
        self._combo_label_watch_started = True
        self._schedule_combo_label_sync()

    def _schedule_combo_label_sync(self):
        """Re-assert every labelled combobox once the event loop is idle.

        v8.59 FIX: the option variables hold bare codes ("0"/"1"/"1".."4")
        while the widgets must show descriptive labels. Setting the text
        only from the discrete call sites that happen to know about it was
        fragile -- Tk can reset a readonly combobox's text when its values
        list is reconfigured or when a selection lands after our update,
        which left the entry blank. This runs *after* Tk has finished its
        own event handling (after_idle), so the label always wins and the
        text never goes missing.
        """
        if getattr(self, "_combo_label_sync_pending", False):
            return
        if getattr(self, "_combo_label_sync_active", False):
            # Already inside the idle pass; do not schedule another one.
            return
        if not getattr(self, "_combo_label_watch_started", False):
            # The GUI is still being constructed; the startup pass after
            # __init__ schedules the first re-assert.
            return
        self._combo_label_sync_pending = True

        def _run():
            self._combo_label_sync_pending = False
            self._combo_label_sync_active = True
            try:
                for _sync in (self._sync_superres_mode_display,
                              self._sync_ngx_quality_display):
                    try:
                        _sync(reassert=False)
                    except tk.TclError:
                        pass
                for _combo, _val in (
                        (getattr(self, "stage1_level_combo", None),
                         self.stage1_upscale_level_var),
                        (getattr(self, "stage2_level_combo", None),
                         self.stage2_upscale_level_var)):
                    if _combo is None:
                        continue
                    try:
                        _selected = self._current_stage_selection(
                            self.stage1_upscale_algo_var
                            if _val is self.stage1_upscale_level_var
                            else self.stage2_upscale_algo_var)
                        _raw = str(_val.get() or "").strip()
                        _label = (STAGE_UPSCALE_INHERIT_LABEL
                                  if _raw == STAGE_UPSCALE_INHERIT
                                  else stage_level_display(_raw, _selected))
                        if _combo.get() != _label:
                            _combo.set(_label)
                    except tk.TclError:
                        pass
            finally:
                self._combo_label_sync_active = False

        try:
            self.root.after_idle(_run)
        except (AttributeError, tk.TclError):
            _run()

    def _sync_superres_mode_display(self, reassert=True):
        """Show the descriptive label for the stored SuperRes mode."""
        if not hasattr(self, "superres_mode_combo"):
            return
        raw = str(self.nvenc_superres_mode_var.get() or "").strip()
        # Tolerate a label that leaked into a preset.
        if raw not in NVVFX_SUPERRES_MODE_LABELS:
            raw = stage_level_from_display(raw, "nvvfx-superres")
            if raw == STAGE_UPSCALE_INHERIT or raw not in NVVFX_SUPERRES_MODE_LABELS:
                raw = DEFAULT_NVENC_SUPERRES_MODE
            if self.nvenc_superres_mode_var.get() != raw:
                self.nvenc_superres_mode_var.set(raw)
        label = NVVFX_SUPERRES_MODE_LABELS.get(raw, raw)
        if self.superres_mode_combo.get() != label:
            self.superres_mode_combo.set(label)
        if reassert:
            self._schedule_combo_label_sync()

    def _apply_denoise_preset(self, event=None):
        preset_name = self.denoise_preset_var.get()
        if preset_name == "Custom" or preset_name not in DENOISE_PRESETS:
            return
        preset = DENOISE_PRESETS[preset_name]

        # We need to temporarily unbind the traces that normally flip the preset to Custom,
        # otherwise setting these values programmatically will just flip it right back.
        # But for simplicity in Tkinter, we can just let it flip and then force it back at the end.
        for key, value in preset.items():
            var_name = key + "_var"
            if hasattr(self, var_name):
                getattr(self, var_name).set(value)

        self.denoise_preset_var.set(preset_name)
        self._sync_denoise_controls()

        # update jobs with the new full denoise state
        self._update_selected_jobs('nvenc_nvvfx_denoise')

    def _on_denoise_manual_edit(self, *args):
        if not getattr(self, '_is_loading_job_to_gui', False):
            self.denoise_preset_var.set("Custom")

    def _sync_denoise_controls(self, *args):
        is_nvencc = (self.encoder_backend_var.get() in ["nvencc_only", "nvencc_video_with_ffmpeg_audio"])

        def set_state(widgets, enabled):
            for widget in widgets:
                if hasattr(self, widget):
                    self._set_widget_state_recursive(getattr(self, widget), "normal" if enabled and is_nvencc else "disabled")

        if hasattr(self, "nvvfx_denoise_strength_combo"):
            enabled = self.nvenc_nvvfx_denoise_var.get()
            self._set_widget_state_recursive(self.nvvfx_denoise_strength_combo, "readonly" if enabled and is_nvencc else "disabled")

        set_state(["knn_radius_entry", "knn_strength_entry", "knn_lerp_entry", "knn_th_lerp_entry"], self.nvenc_denoise_knn_var.get())
        set_state(["pmd_apply_count_entry", "pmd_strength_entry", "pmd_threshold_entry"], self.nvenc_denoise_pmd_var.get())
        set_state(["nlmeans_sigma_entry", "nlmeans_h_entry"], self.nvenc_denoise_nlmeans_var.get())
        set_state(["dct_step_entry", "dct_sigma_entry"], self.nvenc_denoise_dct_var.get())
        set_state(["fft3d_sigma_entry", "fft3d_amount_entry"], self.nvenc_denoise_fft3d_var.get())

        if hasattr(self, "conv3d_matrix_combo"):
            enabled = self.nvenc_denoise_conv3d_var.get()
            self._set_widget_state_recursive(self.conv3d_matrix_combo, "readonly" if enabled and is_nvencc else "disabled")
            set_state(["conv3d_fast_check"], enabled)

    def _sync_superres_strength_controls(self):
        """Apply the Specify checkbox state to the strength entry.

        When Specify is off the entry is disabled and the stored option is
        forced back to "not specified", so the superres-strength token is
        omitted. This is the only place that clears it.
        """
        enabled = bool(self.nvenc_superres_strength_specify_var.get())
        if not enabled and self.nvenc_superres_strength_var.get() != "":
            self.nvenc_superres_strength_var.set("")
        if hasattr(self, "nvenc_superres_strength_entry"):
            self.nvenc_superres_strength_entry.config(
                state="normal" if enabled else "disabled")
        if hasattr(self, "nvenc_superres_strength_specify_check"):
            self.nvenc_superres_strength_specify_check.config(state="normal")

    def _commit_main_strength(self):
        """Validate and normalize the main superres-strength entry."""
        if not self.nvenc_superres_strength_specify_var.get():
            return
        text = self.nvenc_superres_strength_var.get()
        norm = normalize_strength_value(text)
        if norm is None:
            low, high = NVVFX_SUPERRES_STRENGTH_RANGE
            messagebox.showwarning(
                "Invalid SuperRes Strength",
                f"Enter a number between {low:g} and {high:g}, for example 0.8.\n"
                f"'{text}' was not applied; superres-strength will be omitted.")
            self.nvenc_superres_strength_var.set("")
            self._update_selected_jobs('nvenc_superres_strength')
            return
        if norm != text:
            self.nvenc_superres_strength_var.set(norm)
        self._update_selected_jobs('nvenc_superres_strength')

    def _commit_stage_strength(self, specify_var, strength_var, job_key):
        """Validate a per-stage strength entry.

        Unticked Specify means "inherit the main strength" ("source").
        Ticked with the word "off" means "send no strength for this hop"
        even when the main control has one. Ticked with a value must be a
        valid 0.0-1.0 float.
        """
        if not specify_var.get():
            if strength_var.get() != STAGE_UPSCALE_INHERIT:
                strength_var.set(STAGE_UPSCALE_INHERIT)
            self._update_selected_jobs(job_key)
            return
        text = str(strength_var.get() or "").strip()
        if text.lower() == STAGE_STRENGTH_OFF:
            if strength_var.get() != STAGE_STRENGTH_OFF:
                strength_var.set(STAGE_STRENGTH_OFF)
            self._update_selected_jobs(job_key)
            return
        norm = normalize_strength_value(text)
        if norm is None:
            low, high = NVVFX_SUPERRES_STRENGTH_RANGE
            messagebox.showwarning(
                "Invalid SuperRes Strength",
                f"Enter a number between {low:g} and {high:g} (for example 0.8), "
                f"type {STAGE_STRENGTH_OFF} to send no strength for this hop, "
                f"or untick Specify to inherit the main value.\n"
                f"'{text}' was not applied.")
            strength_var.set(STAGE_UPSCALE_INHERIT)
            specify_var.set(False)
            self._update_selected_jobs(job_key)
            return
        if strength_var.get() != norm:
            strength_var.set(norm)
        self._update_selected_jobs(job_key)

    def _update_upscale_algo_options(self):
        backend = self.encoder_backend_var.get()
        if backend in ["nvencc_with_ffmpeg", "nvencc_only", "nvencc_video_with_ffmpeg_audio"]:
            values = ["nearest", "bilinear", "bicubic", "lanczos", "spline36", "nvvfx-superres", "ngx-vsr"]
        else:
            values = ["nearest", "bilinear", "bicubic", "lanczos"]
        if hasattr(self, "upscale_algo_combo"):
            self.upscale_algo_combo.config(values=values)
        if self.upscale_algo_var.get() not in values:
            self.upscale_algo_var.set(DEFAULT_UPSCALE_ALGO)

    def _stage_algo_available(self):
        """Algorithms the per-stage pickers may offer.

        The AI upscalers need an NVEncC-backed encoder backend, exactly
        like the main Upscale Algo dropdown.
        """
        backend = self.encoder_backend_var.get()
        if backend in ("nvencc_with_ffmpeg", "nvencc_only",
                       "nvencc_video_with_ffmpeg_audio"):
            return tuple(STAGE_UPSCALE_ALGOS)
        return tuple(CLASSICAL_UPSCALE_ALGOS)

    def _current_stage_selection(self, var):
        """Resolve a stage picker to a concrete algorithm for the UI.

        "source" (Same as main control) is shown as the algorithm it
        actually inherits, clamped to what the current backend supports.
        """
        raw = str(var.get() or "").strip()
        if raw == STAGE_UPSCALE_INHERIT or not raw:
            main = str(self.upscale_algo_var.get() or "").strip()
            if main in self._stage_algo_available():
                return main
            return "lanczos" if "lanczos" in self._stage_algo_available() else "bicubic"
        if raw in self._stage_algo_available():
            return raw
        return "lanczos" if "lanczos" in self._stage_algo_available() else "bicubic"

    def _update_multi_stage_options(self):
        """Sync the Multi-stage Upscaling box with the current state.

        Runs on every backend / upscale-algo / stage-algo change. Keeps
        the per-stage level dropdowns in step with their resolved
        algorithm, and enables the checkbox on any NVEncC-backed encoder
        so a preset can be checked ahead of choosing an AI upscaler.

        v8.59 FIX: visibility follows the checkbox alone. Earlier the box
        was gated on a second, stricter condition (NVEncC backend AND an
        AI algorithm selected), so checking the box while the main algo
        was still bicubic/lanczos -- or before switching the backend --
        left it hidden and looked broken. The render path still decides
        on its own whether a chain actually runs, and the stage algo
        dropdowns are already limited to what the backend supports.
        """
        backend = self.encoder_backend_var.get()
        nvencc_backend = backend in ("nvencc_with_ffmpeg", "nvencc_only",
                                     "nvencc_video_with_ffmpeg_audio")
        available = self._stage_algo_available()
        # v8.59: the checkbox is enabled on any NVEncC-backed encoder,
        # even while the current algorithm is classical, so the state can
        # be prepared before switching to an AI upscaler.
        if hasattr(self, "multi_stage_superres_check"):
            self._set_widget_state_recursive(
                self.multi_stage_superres_check,
                "normal" if nvencc_backend else "disabled")
        if hasattr(self, "multi_stage_frame"):
            if self.multi_stage_superres_var.get():
                self.multi_stage_frame.pack(fill=tk.X, pady=(5, 0))
            else:
                self.multi_stage_frame.pack_forget()
        for (algo_var, level_var, algo_combo, level_combo,
             str_spec_var, str_var, str_entry, str_check) in (
                (self.stage1_upscale_algo_var, self.stage1_upscale_level_var,
                 getattr(self, "stage1_algo_combo", None),
                 getattr(self, "stage1_level_combo", None),
                 self.stage1_upscale_strength_specify_var,
                 self.stage1_upscale_strength_var,
                 getattr(self, "stage1_strength_entry", None),
                 getattr(self, "stage1_strength_specify_check", None)),
                (self.stage2_upscale_algo_var, self.stage2_upscale_level_var,
                 getattr(self, "stage2_algo_combo", None),
                 getattr(self, "stage2_level_combo", None),
                 self.stage2_upscale_strength_specify_var,
                 self.stage2_upscale_strength_var,
                 getattr(self, "stage2_strength_entry", None),
                 getattr(self, "stage2_strength_specify_check", None))):
            selected = self._current_stage_selection(algo_var)
            if algo_combo is not None:
                algo_combo.config(values=[STAGE_UPSCALE_INHERIT_LABEL] + list(available))
            if level_combo is None:
                continue
            _lvl_vals = list(STAGE_UPSCALE_LEVELS.get(selected, []))
            if _lvl_vals:
                _main_level = (self.nvenc_superres_mode_var.get()
                               if selected == "nvvfx-superres"
                               else self.nvenc_ngx_vsr_quality_var.get())
                if _main_level not in _lvl_vals:
                    _main_level = _lvl_vals[0]
                # v8.59: ngx-vsr entries carry their quality meaning and
                # nvvfx-superres entries carry the mode priority, so the
                # stored value is always shown as its descriptive label.
                level_combo.config(values=stage_level_display_options(selected, True),
                                   state="readonly")
                _lvl_cur = str(level_var.get() or "").strip()
                # PATCHED: normalize multi-stage level display values
                _lvl_cur = stage_level_from_display(_lvl_cur, selected)
                if _lvl_cur and _lvl_cur != STAGE_UPSCALE_INHERIT and _lvl_cur not in _lvl_vals:
                    level_var.set(STAGE_UPSCALE_INHERIT)
                    _lvl_cur = STAGE_UPSCALE_INHERIT
                _lvl_display = (STAGE_UPSCALE_INHERIT_LABEL
                                if _lvl_cur == STAGE_UPSCALE_INHERIT
                                else stage_level_display(_lvl_cur, selected))
                if level_combo.get() != _lvl_display:
                    level_combo.set(_lvl_display)
            else:
                # Classical algorithms have no level anywhere in the pipeline.
                level_combo.config(values=[STAGE_UPSCALE_INHERIT_LABEL],
                                   state="disabled")
                if level_var.get() != STAGE_UPSCALE_INHERIT:
                    level_var.set(STAGE_UPSCALE_INHERIT)
                if level_combo.get() != STAGE_UPSCALE_INHERIT_LABEL:
                    level_combo.set(STAGE_UPSCALE_INHERIT_LABEL)
            # v8.59: the strength control only means something for
            # nvvfx-superres, so disable it for ngx-vsr and the
            # classical algorithms. The backing variables are NOT
            # reset here, so a strength value typed while nvvfx-superres
            # was selected survives a temporary switch to another
            # algorithm and is still written into the preset on Save.
            # PATCHED: preserve multi-stage strength across algo changes
            _str_ok = selected == "nvvfx-superres"
            if str_entry is not None:
                str_entry.config(
                    state="normal" if (_str_ok and str_spec_var.get()) else "disabled")
            if str_check is not None:
                str_check.config(state="normal" if _str_ok else "disabled")
        # Re-assert every labelled combobox text once Tk is idle, so a
        # re-configured values list or a pending selection cannot leave a
        # level/mode/quality entry blank.
        self._schedule_combo_label_sync()

    def _toggle_superres_options(self):
        backend = self.encoder_backend_var.get()
        algo = self.upscale_algo_var.get()
        enable_superres = backend in ["nvencc_with_ffmpeg", "nvencc_only",
                                      "nvencc_video_with_ffmpeg_audio"] and algo == "nvvfx-superres"
        enable_ngx = backend in ["nvencc_with_ffmpeg", "nvencc_only",
                                 "nvencc_video_with_ffmpeg_audio"] and algo == "ngx-vsr"
        enable_nvencc_features = backend in ["nvencc_with_ffmpeg", "nvencc_only",
                                             "nvencc_video_with_ffmpeg_audio"]
        enable_ffmpeg_features = backend in ["ffmpeg_only", "nvencc_with_ffmpeg"]
        if hasattr(self, "superres_mode_combo"):
            self.superres_mode_combo.config(state="readonly" if enable_superres else "disabled")
        if hasattr(self, "ngx_vsr_quality_combo"):
            self.ngx_vsr_quality_combo.config(state="readonly" if enable_ngx else "disabled")
        # v8.59: the strength row is part of the nvvfx-superres block.
        if hasattr(self, "nvenc_superres_strength_specify_check"):
            self.nvenc_superres_strength_specify_check.config(
                state="normal" if enable_superres else "disabled")
        if hasattr(self, "nvenc_superres_strength_entry"):
            self.nvenc_superres_strength_entry.config(
                state="normal" if (enable_superres
                                   and self.nvenc_superres_strength_specify_var.get())
                else "disabled")
        # Re-assert the descriptive labels whenever a selector becomes
        # usable, in case they were populated before the widget existed
        # (e.g. a preset loaded at startup).
        if enable_ngx:
            self._sync_ngx_quality_display()
        if enable_superres:
            self._sync_superres_mode_display()
        # v8.59: the multi-stage toggle is meaningful only for the two AI
        # upscalers on an NVEncC-backed backend.
        if hasattr(self, "multi_stage_superres_check"):
            self._set_widget_state_recursive(
                self.multi_stage_superres_check,
                "normal" if (enable_superres or enable_ngx) else "disabled")
        self._update_multi_stage_options()
        if hasattr(self, "nvvfx_denoise_check"):
            for check in [self.nvvfx_denoise_check, self.knn_denoise_check, self.pmd_denoise_check,
                          self.nlmeans_denoise_check, self.dct_denoise_check, self.fft3d_denoise_check, self.conv3d_denoise_check]:
                self._set_widget_state_recursive(check, "normal" if enable_nvencc_features else "disabled")
        self._sync_denoise_controls()
        if hasattr(self, "ffmpeg_denoise_vulkan_check"):
            self._set_widget_state_recursive(self.ffmpeg_denoise_vulkan_check,
                                             "normal" if enable_ffmpeg_features else "disabled")

    def _toggle_nvencc_color_mode_controls(self):
        is_custom = (getattr(self, "nvencc_color_tag_mode_var", None) and
                     self.nvencc_color_tag_mode_var.get() == "custom")
        state = "readonly" if is_custom else "disabled"
        for widget_name in ["nvencc_output_depth_combo", "nvencc_color_prim_combo",
                            "nvencc_color_transfer_combo", "nvencc_color_matrix_combo"]:
            widget = getattr(self, widget_name, None)
            if widget:
                widget.config(state=state)

    def _set_widget_state_recursive(self, widget, state):
        try:
            widget.configure(state=state)
        except Exception:
            pass
        for child in widget.winfo_children():
            self._set_widget_state_recursive(child, state)

    def _toggle_encoder_family_ui(self):
        is_cpu = (self.encoder_family_var.get() == "cpu_software")
        if is_cpu:
            self.encoder_backend_var.set("ffmpeg_only")
            if hasattr(self, 'cpu_settings_group'):
                self._set_widget_state_recursive(self.cpu_settings_group, "normal")
            if hasattr(self, 'backend_combo'):
                self.backend_combo.config(state="disabled")
        else:
            if hasattr(self, 'cpu_settings_group'):
                self._set_widget_state_recursive(self.cpu_settings_group, "disabled")
            if hasattr(self, 'backend_combo'):
                self.backend_combo.config(state="readonly")

    def _apply_backend_constraints(self):
        backend = self.encoder_backend_var.get()
        is_nvencc_only = backend == "nvencc_only"
        is_nvencc_video_audio = backend == "nvencc_video_with_ffmpeg_audio"
        is_nvencc_video_backend = is_nvencc_only or is_nvencc_video_audio
        # v8.59: the final hop can be an AI upscaler even when the main
        # Upscale Algo dropdown is classical, so consult the resolved
        # stage-2 algorithm as well before deciding who owns the resize.
        use_nvencc_resize = is_nvencc_video_backend or (
            backend == "nvencc_with_ffmpeg" and
            (self.upscale_algo_var.get() in AI_UPSCALE_ALGOS
             or self._current_stage_selection(self.stage2_upscale_algo_var)
             in AI_UPSCALE_ALGOS))
        if is_nvencc_video_backend:
            if self._cached_aspect_state is None:
                self._cached_aspect_state = {
                    "aspect_mode": self.aspect_mode_var.get(),
                    "aspect_blur": self.aspect_blur_var.get(),
                    "aspect_pixelate": self.aspect_pixelate_var.get(),
                    "aspect_ambient": self.aspect_ambient_var.get(),
                    "fruc": self.fruc_var.get(),
                    "fruc_fps": self.fruc_fps_var.get(),
                }
            if self.aspect_mode_var.get() in ["blur", "pixelate", "ambient"]:
                self.aspect_mode_var.set("pad")
            if (self.aspect_blur_var.get() or self.aspect_pixelate_var.get() or
                    self.aspect_ambient_var.get()):
                self.aspect_blur_var.set(False)
                self.aspect_pixelate_var.set(False)
                self.aspect_ambient_var.set(False)
            self.fruc_var.set(False)
            if is_nvencc_only:
                if self._cached_audio_state is None and not self.audio_passthrough_var.get():
                    self._cached_audio_state = {
                        "mono": self.audio_mono_var.get(),
                        "stereo": self.audio_stereo_downmix_var.get(),
                        "sofa": self.audio_stereo_sofalizer_var.get(),
                        "surround": self.audio_surround_51_var.get(),
                        "norm": self.normalize_audio_var.get(),
                        "dyn": self.use_dynaudnorm_var.get(),
                        "lw": self.use_loudness_war_var.get(),
                    }
                self.normalize_audio_var.set(False)
                self.use_dynaudnorm_var.set(False)
                self.use_loudness_war_var.set(False)
                self.audio_mono_var.set(False)
                self.audio_stereo_downmix_var.set(False)
                self.audio_stereo_sofalizer_var.set(False)
                self.audio_surround_51_var.set(False)
                self.audio_passthrough_var.set(True)
        if not is_nvencc_video_backend and self._cached_aspect_state is not None:
            cached_v = self._cached_aspect_state
            self.aspect_mode_var.set(cached_v.get("aspect_mode", self.aspect_mode_var.get()))
            self.aspect_blur_var.set(cached_v.get("aspect_blur", False))
            self.aspect_pixelate_var.set(cached_v.get("aspect_pixelate", False))
            self.aspect_ambient_var.set(cached_v.get("aspect_ambient", False))
            self.fruc_var.set(cached_v.get("fruc", False))
            self.fruc_fps_var.set(cached_v.get("fruc_fps", self.fruc_fps_var.get()))
            self._cached_aspect_state = None
        if not is_nvencc_only and self._cached_audio_state is not None:
            self.audio_passthrough_var.set(False)
            self.audio_mono_var.set(self._cached_audio_state.get("mono", False))
            self.audio_stereo_downmix_var.set(self._cached_audio_state.get("stereo", False))
            self.audio_stereo_sofalizer_var.set(self._cached_audio_state.get("sofa", False))
            self.audio_surround_51_var.set(self._cached_audio_state.get("surround", False))
            self.normalize_audio_var.set(self._cached_audio_state.get("norm", False))
            self.use_dynaudnorm_var.set(self._cached_audio_state.get("dyn", False))
            self.use_loudness_war_var.set(self._cached_audio_state.get("lw", False))
            self._cached_audio_state = None
        if hasattr(self, "burn_subtitles_cb"):
            self.burn_subtitles_cb.config(state="normal")
        if hasattr(self, "title_burn_cb"):
            self.title_burn_cb.config(state="normal")
        for rb in [getattr(self, "aspect_crop_rb", None), getattr(self, "aspect_pad_rb", None),
                   getattr(self, "aspect_stretch_rb", None)]:
            if rb:
                rb.config(state="normal")
        for cb in [getattr(self, "aspect_blur_cb", None), getattr(self, "aspect_pixelate_cb", None),
                   getattr(self, "aspect_ambient_cb", None)]:
            if cb:
                cb.config(state="disabled" if is_nvencc_video_backend else "normal")
        if hasattr(self, "pad_color_btn"):
            self.pad_color_btn.config(state="disabled" if use_nvencc_resize else "normal")
        if hasattr(self, "orientation_both_rb"):
            self.orientation_both_rb.config(state="normal")
        if hasattr(self, "orientation_hybrid_rb"):
            self.orientation_hybrid_rb.config(state="normal")
        if hasattr(self, "orientation_hybrid_duo_rb"):
            self.orientation_hybrid_duo_rb.config(state="normal")
        for tab in [getattr(self, "audio_tab", None), getattr(self, "loudness_tab", None),
                    getattr(self, "subtitle_tab", None), getattr(self, "title_tab", None)]:
            if tab:
                if is_nvencc_video_audio:
                    self._set_widget_state_recursive(tab, "normal")
                elif is_nvencc_only:
                    if tab in [self.subtitle_tab, self.title_tab]:
                        self._set_widget_state_recursive(tab, "normal")
                    else:
                        self._set_widget_state_recursive(tab, "disabled")
                else:
                    self._set_widget_state_recursive(tab, "normal")
        if hasattr(self, "audio_notice_frame") and hasattr(self, "audio_notice_label"):
            if is_nvencc_only:
                self.audio_notice_label.config(
                    text="⚠️ In 'nvencc_only' mode, basic audio (Passthrough, Mono, Stereo Downmix, "
                         "5.1 Surround) works natively via libavcodec.\n"
                         "⚠️ Sofalizer (3D HRTF convolution) and Loudness Normalization are disabled. "
                         "For those features, select 'nvencc_video_with_ffmpeg_audio'.")
                self.audio_notice_frame.pack(fill=tk.X, pady=(0, 8), before=self.audio_cb_mono.master)
                self.audio_notice_label.configure(state="normal")
            else:
                self.audio_notice_frame.pack_forget()
        self._update_audio_options_ui()
        self._toggle_audio_norm_options()
        self._update_upscale_algo_options()
        self._toggle_superres_options()
        self._update_chroma_options()

    def _toggle_audio_norm_options(self):
        backend = self.encoder_backend_var.get()
        is_nvencc_only = (backend == "nvencc_only")
        is_passthrough = self.audio_passthrough_var.get()
        if is_nvencc_only or is_passthrough:
            state_ln = state_dyn = state_lw = "disabled"
        else:
            state_ln = "normal" if self.normalize_audio_var.get() else "disabled"
            state_dyn = "normal" if self.use_dynaudnorm_var.get() else "disabled"
            state_lw = "normal" if self.use_loudness_war_var.get() else "disabled"
        for widget in [self.loudness_target_entry, self.loudness_range_entry, self.true_peak_entry]:
            widget.config(state=state_ln)
        for widget in [self.dyn_frame_len_entry, self.dyn_gauss_win_entry, self.dyn_peak_entry,
                       self.dyn_max_gain_entry]:
            widget.config(state=state_dyn)
        for widget in [self.comp_threshold_entry, self.comp_ratio_entry, self.comp_makeup_entry,
                       self.comp_attack_entry, self.comp_release_entry, self.limit_limit_entry]:
            widget.config(state=state_lw)
        self._update_selected_jobs("normalize_audio", "use_dynaudnorm", "use_loudness_war")

    def _update_audio_options_ui(self):
        target_code = DELIVERY_TARGET_LOOKUP.get(self.audio_delivery_target_var.get(), "custom")
        if target_code != "custom":
            archival = (target_code == "archival")
            sofa_state = "disabled" if archival else "normal"
            sofa_limit_state = "normal" if (not archival and self.sofa_limiter_var.get()) else "disabled"
            if hasattr(self, "sofa_entry"):
                self.sofa_entry.config(state=sofa_state)
            if hasattr(self, "sofa_browse_btn"):
                self.sofa_browse_btn.config(state=sofa_state)
            if hasattr(self, "sofa_gain_entry"):
                self.sofa_gain_entry.config(state=sofa_state)
            if hasattr(self, "sofa_norm_cb"):
                self.sofa_norm_cb.config(state=sofa_state)
            if hasattr(self, "sofa_limiter_cb"):
                self.sofa_limiter_cb.config(state=sofa_state)
            if hasattr(self, "sofa_limiter_limit_entry"):
                self.sofa_limiter_limit_entry.config(state=sofa_limit_state)
            for e in getattr(self, "sofa_spk_entries", {}).values():
                e.config(state=sofa_state)
            self._update_selected_jobs("sofa_file", "sofa_gain", "sofa_normalize",
                                       "sofa_limiter", "sofa_limiter_limit", "sofa_speakers")
            return
        backend = self.encoder_backend_var.get()
        is_nvencc_only = (backend == "nvencc_only")
        if is_nvencc_only:
            self.audio_stereo_sofalizer_var.set(False)
            self.audio_cb_sofa.config(state="disabled")
            self.sofa_entry.config(state="disabled")
            self.sofa_browse_btn.config(state="disabled")
            self.sofa_gain_entry.config(state="disabled")
            self.sofa_norm_cb.config(state="disabled")
            self.sofa_limiter_cb.config(state="disabled")
            self.sofa_limiter_limit_entry.config(state="disabled")
            for e in self.sofa_spk_entries.values():
                e.config(state="disabled")
            if hasattr(self, 'loudness_war_checkbox'):
                self.loudness_war_checkbox.config(state="disabled")
            if hasattr(self, 'dyn_norm_checkbox'):
                self.dyn_norm_checkbox.config(state="disabled")
            if hasattr(self, 'audio_norm_checkbox'):
                self.audio_norm_checkbox.config(state="disabled")
            if hasattr(self, 'measure_loudness_checkbox'):
                self.measure_loudness_checkbox.config(state="disabled")
            self._toggle_audio_norm_options()
            proc_state = "normal" if not any([
                self.audio_mono_var.get(), self.audio_stereo_downmix_var.get(),
                self.audio_surround_51_var.get()]) else "disabled"
            for cb in [self.audio_cb_mono, self.audio_cb_stereo, self.audio_cb_surround]:
                cb.config(state=proc_state)
            any_proc = any([self.audio_mono_var.get(), self.audio_stereo_downmix_var.get(),
                            self.audio_surround_51_var.get()])
            self.audio_cb_passthrough.config(state="normal" if not any_proc else "disabled")
            self._update_selected_jobs("audio_mono", "audio_stereo_downmix", "audio_stereo_sofalizer",
                                       "audio_surround_51", "audio_passthrough")
            return
        if hasattr(self, 'render_by_chapters_var') and hasattr(self, 'audio_cb_passthrough'):
            if self.render_by_chapters_var.get():
                if self.audio_passthrough_var.get():
                    self.audio_passthrough_var.set(False)
                    if not any([self.audio_mono_var.get(), self.audio_stereo_downmix_var.get(),
                                self.audio_stereo_sofalizer_var.get(),
                                self.audio_surround_51_var.get()]):
                        self.audio_stereo_downmix_var.set(True)
                self.audio_cb_passthrough.config(state="disabled")
            else:
                self.audio_cb_passthrough.config(state="normal")
        is_passthrough = self.audio_passthrough_var.get()
        is_sofalizer = self.audio_stereo_sofalizer_var.get()
        if is_passthrough:
            self.audio_mono_var.set(False)
            self.audio_stereo_downmix_var.set(False)
            self.audio_stereo_sofalizer_var.set(False)
            self.audio_surround_51_var.set(False)
            proc_state = "disabled"
            if hasattr(self, 'loudness_war_checkbox'):
                self.loudness_war_checkbox.config(state="disabled")
            if hasattr(self, 'dyn_norm_checkbox'):
                self.dyn_norm_checkbox.config(state="disabled")
            if hasattr(self, 'audio_norm_checkbox'):
                self.audio_norm_checkbox.config(state="disabled")
            if hasattr(self, 'measure_loudness_checkbox'):
                self.measure_loudness_checkbox.config(state="disabled")
        else:
            proc_state = "normal"
            if hasattr(self, 'loudness_war_checkbox'):
                self.loudness_war_checkbox.config(state="normal")
            if hasattr(self, 'dyn_norm_checkbox'):
                self.dyn_norm_checkbox.config(state="normal")
            if hasattr(self, 'audio_norm_checkbox'):
                self.audio_norm_checkbox.config(state="normal")
            if hasattr(self, 'measure_loudness_checkbox'):
                self.measure_loudness_checkbox.config(state="normal")
        self._toggle_audio_norm_options()
        for cb in [self.audio_cb_mono, self.audio_cb_stereo, self.audio_cb_sofa, self.audio_cb_surround]:
            cb.config(state=proc_state)
        any_proc_selected = any([
            self.audio_mono_var.get(), self.audio_stereo_downmix_var.get(),
            self.audio_stereo_sofalizer_var.get(), self.audio_surround_51_var.get()])
        if hasattr(self, 'render_by_chapters_var') and not self.render_by_chapters_var.get():
            self.audio_cb_passthrough.config(state="disabled" if any_proc_selected else "normal")
        sofa_state = "normal" if is_sofalizer and not is_passthrough else "disabled"
        sofa_limit_state = "normal" if (sofa_state == "normal" and self.sofa_limiter_var.get()) else "disabled"
        self.sofa_entry.config(state=sofa_state)
        self.sofa_browse_btn.config(state=sofa_state)
        self.sofa_gain_entry.config(state=sofa_state)
        self.sofa_norm_cb.config(state=sofa_state)
        self.sofa_limiter_cb.config(state=sofa_state)
        self.sofa_limiter_limit_entry.config(state=sofa_limit_state)
        for e in self.sofa_spk_entries.values():
            e.config(state=sofa_state)
        self._update_selected_jobs("audio_mono", "audio_stereo_downmix", "audio_stereo_sofalizer",
                                   "audio_surround_51", "audio_passthrough", "sofa_file", "sofa_gain",
                                   "sofa_normalize", "sofa_limiter", "sofa_limiter_limit", "sofa_speakers")

    def update_status(self, message):
        self.status_var.set(message)

    def update_progress(self, percent):
        try:
            self.root.after(0, lambda: self.progress_bar.config(value=percent))
        except Exception:
            pass

    def _update_selected_jobs(self, *keys_to_update):
        if self._is_loading_job_to_gui:
            return
        selected_indices = self.job_listbox.curselection()
        if not selected_indices:
            return
        current_options = self.get_current_gui_options()
        options_to_apply = {key: current_options[key] for key in keys_to_update if key in current_options}
        if options_to_apply:
            for index in selected_indices:
                job = self.processing_jobs[index]
                job['options'].update(options_to_apply)

    def get_current_gui_options(self):
        return {
            "output_mode": self.output_mode_var.get(),
            "resolution": self.resolution_var.get(), "upscale_algo": self.upscale_algo_var.get(),
            "output_format": self.output_format_var.get(), "video_codec": self.video_codec_var.get(),
            "encoder_backend": self.encoder_backend_var.get(),
            "nvenc_nvvfx_denoise": self.nvenc_nvvfx_denoise_var.get(),
            "nvenc_nvvfx_denoise_strength": self.nvenc_nvvfx_denoise_strength_var.get(),
            "nvenc_denoise_knn": self.nvenc_denoise_knn_var.get(),
            "nvenc_denoise_knn_radius": self.nvenc_denoise_knn_radius_var.get(),
            "nvenc_denoise_knn_strength": self.nvenc_denoise_knn_strength_var.get(),
            "nvenc_denoise_knn_lerp": self.nvenc_denoise_knn_lerp_var.get(),
            "nvenc_denoise_knn_th_lerp": self.nvenc_denoise_knn_th_lerp_var.get(),
            "nvenc_denoise_pmd": self.nvenc_denoise_pmd_var.get(),
            "nvenc_denoise_pmd_apply_count": self.nvenc_denoise_pmd_apply_count_var.get(),
            "nvenc_denoise_pmd_strength": self.nvenc_denoise_pmd_strength_var.get(),
            "nvenc_denoise_pmd_threshold": self.nvenc_denoise_pmd_threshold_var.get(),
            "nvenc_denoise_nlmeans": self.nvenc_denoise_nlmeans_var.get(),
            "nvenc_denoise_nlmeans_sigma": self.nvenc_denoise_nlmeans_sigma_var.get(),
            "nvenc_denoise_nlmeans_h": self.nvenc_denoise_nlmeans_h_var.get(),
            "nvenc_denoise_dct": self.nvenc_denoise_dct_var.get(),
            "nvenc_denoise_dct_step": self.nvenc_denoise_dct_step_var.get(),
            "nvenc_denoise_dct_sigma": self.nvenc_denoise_dct_sigma_var.get(),
            "nvenc_denoise_fft3d": self.nvenc_denoise_fft3d_var.get(),
            "nvenc_denoise_fft3d_sigma": self.nvenc_denoise_fft3d_sigma_var.get(),
            "nvenc_denoise_fft3d_amount": self.nvenc_denoise_fft3d_amount_var.get(),
            "nvenc_denoise_conv3d": self.nvenc_denoise_conv3d_var.get(),
            "nvenc_denoise_conv3d_matrix": self.nvenc_denoise_conv3d_matrix_var.get(),
            "nvenc_denoise_conv3d_fast": self.nvenc_denoise_conv3d_fast_var.get(),
            # v8.59: these two comboboxes display descriptive labels while
            # the option must stay the bare code. Normalize on read so a
            # label can never be persisted into a preset, job option, or
            # the job hash.
            "nvenc_superres_mode": option_value_from_label(
                self.nvenc_superres_mode_var.get(), "nvvfx-superres",
                DEFAULT_NVENC_SUPERRES_MODE),
            "nvenc_superres_strength": self.nvenc_superres_strength_var.get(),
            "multi_stage_superres": self.multi_stage_superres_var.get(),
            "stage1_upscale_algo": self.stage1_upscale_algo_var.get(),
            "stage1_upscale_level": option_value_from_label(
                self.stage1_upscale_level_var.get(),
                self._current_stage_selection(self.stage1_upscale_algo_var),
                DEFAULT_STAGE_UPSCALE_LEVEL),
            "stage1_upscale_strength": self.stage1_upscale_strength_var.get(),
            "stage2_upscale_algo": self.stage2_upscale_algo_var.get(),
            "stage2_upscale_level": option_value_from_label(
                self.stage2_upscale_level_var.get(),
                self._current_stage_selection(self.stage2_upscale_algo_var),
                DEFAULT_STAGE_UPSCALE_LEVEL),
            "stage2_upscale_strength": self.stage2_upscale_strength_var.get(),
            "nvenc_ngx_vsr_quality": option_value_from_label(
                self.nvenc_ngx_vsr_quality_var.get(), "ngx-vsr",
                DEFAULT_NVENC_NGX_VSR_QUALITY),
            "fruc": self.fruc_var.get(), "fruc_fps": self.fruc_fps_var.get(),
            "generate_log": self.generate_log_var.get(),
            "close_gui_on_processing": self.close_gui_var.get(),
            "hibernate_when_done": self.hibernate_when_done_var.get(),
            "render_by_chapters": self.render_by_chapters_var.get(),
            "split_subtitles_by_chapter": self.split_subtitles_by_chapter_var.get(),
            "split_json_by_chapter": self.split_json_by_chapter_var.get(),
            "chapter_json_suffix": self.chapter_json_suffix_var.get(),
            "chapter_metadata_json_path": self.chapter_metadata_json_path_var.get(),
            "orientation": self.orientation_var.get(), "aspect_mode": self.aspect_mode_var.get(),
            "aspect_blur": self.aspect_blur_var.get(), "aspect_pixelate": self.aspect_pixelate_var.get(),
            "aspect_ambient": self.aspect_ambient_var.get(),
            "ambient_engine": self.ambient_engine_var.get(),
            "pad_color": self.pad_color_var.get(),
            "video_offset_x": self.video_offset_x_var.get(), "video_offset_y": self.video_offset_y_var.get(),
            "video_offset_units": self.video_offset_units_var.get(),
            "pixelate_multiplier": self.pixelate_multiplier_var.get(),
            "ambient_spread": self.ambient_spread_var.get(),
            "pixelate_brightness": self.pixelate_brightness_var.get(),
            "pixelate_saturation": self.pixelate_saturation_var.get(),
            "blur_sigma": self.blur_sigma_var.get(), "blur_steps": self.blur_steps_var.get(),
            "horizontal_aspect": self.horizontal_aspect_var.get(),
            "vertical_aspect": self.vertical_aspect_var.get(),
            "merged_aspect": self.merged_aspect_var.get(),
            "burn_subtitles": self.burn_subtitles_var.get(),
            "override_bitrate": self.override_bitrate_var.get(),
            "manual_bitrate": self.manual_bitrate_var.get(),
            "max_size_mb": self.max_size_mb_var.get(), "max_duration": self.max_duration_var.get(),
            "add_blank_end": self.add_blank_end_var.get(),
            "blank_end_duration": self.blank_end_duration_var.get(),
            "use_dynaudnorm": self.use_dynaudnorm_var.get(),
            "dyn_frame_len": self.dyn_frame_len_var.get(), "dyn_gauss_win": self.dyn_gauss_win_var.get(),
            "dyn_peak": self.dyn_peak_var.get(), "dyn_max_gain": self.dyn_max_gain_var.get(),
            "use_loudness_war": self.use_loudness_war_var.get(),
            "comp_threshold": self.comp_threshold_var.get(), "comp_ratio": self.comp_ratio_var.get(),
            "comp_attack": self.comp_attack_var.get(), "comp_release": self.comp_release_var.get(),
            "comp_makeup": self.comp_makeup_var.get(), "limit_limit": self.limit_limit_var.get(),
            "measure_loudness": self.measure_loudness_var.get(),
            # === v8.25 ===
            "loudness_apply_mono": self.loudness_apply_mono_var.get(),
            "loudness_apply_stereo": self.loudness_apply_stereo_var.get(),
            "loudness_apply_surround_51": self.loudness_apply_surround_51_var.get(),
            "loudness_apply_eclipsa": self.loudness_apply_eclipsa_var.get(),
            "normalize_audio": self.normalize_audio_var.get(),
            "loudness_target": self.loudness_target_var.get(), "loudness_range": self.loudness_range_var.get(),
            "true_peak": self.true_peak_var.get(),
            "audio_mono": self.audio_mono_var.get(),
            "audio_stereo_downmix": self.audio_stereo_downmix_var.get(),
            "audio_stereo_sofalizer": self.audio_stereo_sofalizer_var.get(),
            "audio_surround_51": self.audio_surround_51_var.get(),
            "audio_passthrough": self.audio_passthrough_var.get(),
            "audio_delivery_target": DELIVERY_TARGET_LOOKUP.get(
                self.audio_delivery_target_var.get(), DEFAULT_DELIVERY_TARGET),
            "sofa_file": self.sofa_file_var.get(),
            "sofa_gain": self.sofa_gain_var.get(),
            "sofa_normalize": self.sofa_normalize_var.get(),
            "sofa_limiter": self.sofa_limiter_var.get(),
            "sofa_limiter_limit": self.sofa_limiter_limit_var.get(),
            "sofa_speakers": self._build_sofa_speakers_string(),
            "lut_file": self.lut_file_var.get(),
            "hybrid_top_aspect": self.hybrid_top_aspect_var.get(),
            "hybrid_block_offset_units": self.hybrid_block_offset_units_var.get(),
            "hybrid_top_mode": self.hybrid_top_mode_var.get(),
            "hybrid_top_path": self.hybrid_top_path_var.get(),
            "hybrid_top_offset_x": self.hybrid_top_offset_x_var.get(),
            "hybrid_top_offset_y": self.hybrid_top_offset_y_var.get(),
            "hybrid_top_zoom": self.hybrid_top_zoom_var.get(),
            "hybrid_top_pad_color": self.hybrid_top_pad_color_var.get(),
            "hybrid_bottom_aspect": self.hybrid_bottom_aspect_var.get(),
            "hybrid_bottom_mode": self.hybrid_bottom_mode_var.get(),
            "hybrid_bottom_path": self.hybrid_bottom_path_var.get(),
            "hybrid_bottom_offset_x": self.hybrid_bottom_offset_x_var.get(),
            "hybrid_bottom_offset_y": self.hybrid_bottom_offset_y_var.get(),
            "hybrid_bottom_zoom": self.hybrid_bottom_zoom_var.get(),
            "hybrid_bottom_pad_color": self.hybrid_bottom_pad_color_var.get(),
            "hybrid_composite_pad": self.hybrid_composite_pad_var.get(),
            "hybrid_composite_pad_color": self.hybrid_composite_pad_color_var.get(),
            "hybrid_composite_pad_anchor": self.hybrid_composite_pad_anchor_var.get(),
            "hybrid_composite_offset_x": self.hybrid_composite_offset_x_var.get(),
            "hybrid_composite_offset_y": self.hybrid_composite_offset_y_var.get(),
            "hybrid_composite_offset_units": self.hybrid_composite_offset_units_var.get(),
            "hybrid_layout": self.hybrid_layout_var.get(),
            "hybrid_swap_sources": self.hybrid_swap_sources_var.get(),
            "hybrid_top_suffix": self.hybrid_top_suffix_var.get(),
            "hybrid_bot_suffix": self.hybrid_bot_suffix_var.get(),
            "subtitle_font": self.subtitle_font_var.get(),
            "language_font_overrides": self.language_font_overrides,
            "subtitle_font_size": self.subtitle_font_size_var.get(),
            "subtitle_spacing": self.subtitle_spacing_var.get(),
            "subtitle_line_spacing": self.subtitle_line_spacing_var.get(),
            "subtitle_alignment": self.subtitle_alignment_var.get(),
            "subtitle_pipeline": self.subtitle_pipeline_var.get(),
            "subtitle_check_font_compatibility": self.subtitle_check_font_compatibility_var.get(),
            "subtitle_bold": self.subtitle_bold_var.get(),
            "subtitle_italic": self.subtitle_italic_var.get(),
            "subtitle_underline": self.subtitle_underline_var.get(),
            "subtitle_margin_v": self.subtitle_margin_v_var.get(),
            "subtitle_margin_l": self.subtitle_margin_l_var.get(),
            "subtitle_margin_r": self.subtitle_margin_r_var.get(),
            "subtitle_seam_h_offset": self.subtitle_seam_h_offset_var.get(),
            "subtitle_seam_v_offset": self.subtitle_seam_v_offset_var.get(),
            "fill_color": self.fill_color_var.get(), "fill_alpha": self.fill_alpha_var.get(),
            "outline_color": self.outline_color_var.get(), "outline_alpha": self.outline_alpha_var.get(),
            "outline_width": self.outline_width_var.get(),
            "shadow_color": self.shadow_color_var.get(), "shadow_alpha": self.shadow_alpha_var.get(),
            "shadow_offset_x": self.shadow_offset_x_var.get(),
            "shadow_offset_y": self.shadow_offset_y_var.get(),
            "shadow_blur": self.shadow_blur_var.get(),
            "shadow_blur_only": self.shadow_blur_only_var.get(),
            "shadow_spread": self.shadow_spread_var.get(),
            "shadow_blur_mode": self.shadow_blur_mode_var.get(),
            "subtitle_border_style": "3" if "3" in self.subtitle_border_style_var.get() else "1",
            "subtitle_bg_enabled": self.subtitle_bg_enabled_var.get(),
            "subtitle_bg_mode": self.subtitle_bg_mode_var.get(),
            "subtitle_bg_color": self.subtitle_bg_color_var.get(),
            "subtitle_bg_alpha": self.subtitle_bg_alpha_var.get(),
            "subtitle_bg_radius": self.subtitle_bg_radius_var.get(),
            "subtitle_bg_pad_x": self.subtitle_bg_pad_x_var.get(),
            "subtitle_bg_pad_y": self.subtitle_bg_pad_y_var.get(),
            "reformat_subtitles": self.reformat_subtitles_var.get(),
            "wrap_limit": self.wrap_limit_var.get(),
            "subtitle_max_lines": self.subtitle_max_lines_var.get(),
            "preserve_multiline_subs": self.multiline_wrap_var.get(),
            "subfolder_mode": SUBFOLDER_MODE_VALUE_MAP.get(self.subfolder_mode_var.get(), "none"),
            "output_to_subfolders": SUBFOLDER_MODE_VALUE_MAP.get(
                self.subfolder_mode_var.get(), "none") == "format_layout",
            "group_by_resolution": SUBFOLDER_MODE_VALUE_MAP.get(
                self.subfolder_mode_var.get(), "none") == "resolution",
            "output_subfolder_by_subtitle": self.output_subfolder_by_subtitle_var.get(),
            "group_by_preset": self.group_by_preset_var.get(),
            "group_by_video": self.group_by_video_var.get(),
            "group_by_dr": self.group_by_dr_var.get(),
            "group_by_language": self.group_by_language_var.get(),
            "subfolder_override": self.subfolder_override_var.get(),
            "use_sharpening": self.use_sharpening_var.get(),
            "ffmpeg_denoise_vulkan": self.ffmpeg_denoise_vulkan_var.get(),
            "sharpening_algo": self.sharpening_algo_var.get(),
            "sharpening_strength": self.sharpening_strength_var.get(),
            "nvenc_preset": self.nvenc_preset_var.get(),
            "nvenc_tune": self.nvenc_tune_var.get(),
            "nvenc_profile_sdr": self.nvenc_profile_sdr_var.get(),
            "nvenc_profile_hdr": self.nvenc_profile_hdr_var.get(),
            "nvenc_rc_lookahead": self.nvenc_rc_lookahead_var.get(),
            "nvenc_multipass": self.nvenc_multipass_var.get(),
            "nvenc_spatial_aq": self.nvenc_spatial_aq_var.get(),
            "nvenc_temporal_aq": self.nvenc_temporal_aq_var.get(),
            "nvenc_bframes": self.nvenc_bframes_var.get(),
            "nvenc_b_ref_mode": self.nvenc_b_ref_mode_var.get(),
            "nvencc_decode_mode": self.nvencc_decode_mode_var.get(),
            "nvencc_color_tag_mode": self.nvencc_color_tag_mode_var.get(),
            "nvencc_color_prim": self.nvencc_color_prim_var.get(),
            "nvencc_color_transfer": self.nvencc_color_transfer_var.get(),
            "nvencc_color_matrix": self.nvencc_color_matrix_var.get(),
            "nvencc_output_depth": self.nvencc_output_depth_var.get(),
            "nvencc_strict_no_color_tagging": self.nvencc_strict_no_color_tagging_var.get(),
            "nvencc_subburn_shaping": self.nvencc_subburn_shaping_var.get(),
            "nvencc_subburn_brightness": self.nvencc_subburn_brightness_var.get(),
            "nvencc_subburn_contrast": self.nvencc_subburn_contrast_var.get(),
            "nvencc_subburn_transparency": self.nvencc_subburn_transparency_var.get(),
            "nvencc_subburn_ts_offset": self.nvencc_subburn_ts_offset_var.get(),
            "ffmpeg_threads": self.ffmpeg_threads_var.get(),
            "ffmpeg_priority": self.ffmpeg_priority_var.get(),
            "encoder_family": self.encoder_family_var.get(),
            "cpu_x264_preset": self.cpu_x264_preset_var.get(),
            "cpu_x265_preset": self.cpu_x265_preset_var.get(),
            "cpu_svtav1_preset": self.cpu_svtav1_preset_var.get(),
            "cpu_crf": self.cpu_crf_var.get(),
            "output_suffix_override": self.output_suffix_override_var.get(),
            "title_burn_enabled": self.title_burn_var.get(),
            "title_json_suffix": self.title_json_suffix_var.get(),
            "title_remove_hashtags": self.title_remove_hashtags_var.get(),
            "title_enable_emoji": self.title_enable_emoji_var.get(),
            "title_autodetect": self.title_autodetect_var.get(),
            "title_override_text": self.title_override_var.get(),
            "title_fallback_text": self.title_fallback_var.get(),
            "title_start_time": self.title_start_time_var.get(),
            "title_end_time": self.title_end_time_var.get(),
            "title_font": self.title_font_var.get(),
            "title_language_font_overrides": self.title_language_font_overrides,
            "title_check_font_compatibility": self.title_check_font_compatibility_var.get(),
            "title_pipeline": self.subtitle_pipeline_var.get(),
            "title_font_size": self.title_font_size_var.get(),
            "title_spacing": self.title_spacing_var.get(),
            "title_line_spacing": self.title_line_spacing_var.get(),
            "title_reformat": self.title_reformat_var.get(),
            "title_wrap_limit": self.title_wrap_limit_var.get(),
            "title_preserve_line_breaks": self.title_preserve_line_breaks_var.get(),
            "title_max_lines": self.title_max_lines_var.get(),
            "title_bold": self.title_bold_var.get(),
            "title_italic": self.title_italic_var.get(),
            "title_underline": self.title_underline_var.get(),
            "title_alignment": self.title_alignment_var.get(),
            "title_margin_v": self.title_margin_v_var.get(),
            "title_margin_l": self.title_margin_l_var.get(),
            "title_margin_r": self.title_margin_r_var.get(),
            "title_seam_h_offset": self.title_seam_h_offset_var.get(),
            "title_seam_v_offset": self.title_seam_v_offset_var.get(),
            "title_fill_color": self.title_fill_color_var.get(),
            "title_fill_alpha": self.title_fill_alpha_var.get(),
            "title_outline_color": self.title_outline_color_var.get(),
            "title_outline_alpha": self.title_outline_alpha_var.get(),
            "title_outline_width": self.title_outline_width_var.get(),
            "title_shadow_color": self.title_shadow_color_var.get(),
            "title_shadow_alpha": self.title_shadow_alpha_var.get(),
            "title_shadow_offset_x": self.title_shadow_offset_x_var.get(),
            "title_shadow_offset_y": self.title_shadow_offset_y_var.get(),
            "title_shadow_blur": self.title_shadow_blur_var.get(),
            "title_shadow_blur_only": self.title_shadow_blur_only_var.get(),
            "title_shadow_spread": self.title_shadow_spread_var.get(),
            "title_shadow_blur_mode": self.title_shadow_blur_mode_var.get(),
            "title_border_style": "3" if "3" in self.title_border_style_var.get() else "1",
            "title_bg_enabled": self.title_bg_enabled_var.get(),
            "title_bg_mode": self.title_bg_mode_var.get(),
            "title_bg_color": self.title_bg_color_var.get(),
            "title_bg_alpha": self.title_bg_alpha_var.get(),
            "title_bg_radius": self.title_bg_radius_var.get(),
            "title_bg_pad_x": self.title_bg_pad_x_var.get(),
            "title_bg_pad_y": self.title_bg_pad_y_var.get(),
            "chroma_subsampling": self._get_effective_chroma(),
            "color_preset_sdr": self.color_preset_sdr_var.get(),
            "color_preset_hdr": self.color_preset_hdr_var.get(),
            "hdr_master_display": self.hdr_master_display_var.get(),
            "hdr_max_cll": self.hdr_max_cll_var.get(),
            "hdr_to_sdr_lut": self.hdr_to_sdr_lut_var.get(),
            "hdr_embed_lut": self.hdr_embed_lut_var.get(),
            "hdr_lut_file": self.hdr_lut_file_var.get(),
            "dovi_mastering_id": self.dovi_mastering_id_var.get(),
            "dovi_analysis_tuning": self.dovi_analysis_tuning_var.get(),
            "dovi_keep_xml": self.dovi_keep_xml_var.get(),
            "sdr_to_hdr": self.sdr_to_hdr_var.get(),
            "truehdr_pipeline": self.truehdr_pipeline_var.get(),
            "sdr_to_hdr_working_res": self.sdr_to_hdr_res_var.get(),
            "truehdr_contrast": self.truehdr_contrast_var.get(),
            "truehdr_saturation": self.truehdr_saturation_var.get(),
            "truehdr_middlegray": self.truehdr_middlegray_var.get(),
            "nvenc_intermediate_all_i": self.nvenc_intermediate_all_i_var.get(),
        }

    def load_preset_to_gui(self, preset_name):
        preset = self.preset_manager.get_preset(preset_name)
        if not preset:
            return
        dummy_job = {'options': preset['options']}
        self.update_gui_from_job_options(dummy_job)
        triggers = preset['triggers']
        vid_trig = triggers.get('video_trigger')
        self.trigger_video_always_var.set(False)
        self.trigger_video_fallback_var.set(False)
        if vid_trig:
            if vid_trig == "Always (Clean/Backup)":
                self.trigger_video_always_var.set(True)
            elif vid_trig == "Fallback (If No Subs)":
                self.trigger_video_fallback_var.set(True)
        else:
            on_no_sub = triggers.get('on_no_sub', False)
            on_clean_copy = triggers.get('on_clean_copy_if_subs', False)
            if on_no_sub and on_clean_copy:
                self.trigger_video_always_var.set(True)
            elif on_no_sub and not on_clean_copy:
                self.trigger_video_fallback_var.set(True)
        self.trigger_scan_subs_var.set(triggers.get('on_scan_subs', False))
        self.trigger_autodetect_subs_var.set(triggers.get('auto_detect_subs', False))
        suffix_val = triggers.get('suffix_filter')
        suffix_mode = triggers.get('suffix_mode', 'restrict' if suffix_val is not None else 'all')
        if suffix_val is not None or suffix_mode != 'all':
            if suffix_mode == 'include':
                self.trigger_include_suffix_var.set(True)
                self.trigger_suffix_enable_var.set(False)
                self.trigger_suffix_var.set(suffix_val if suffix_val else "")
            elif suffix_mode == 'restrict' or suffix_val is not None:
                self.trigger_suffix_enable_var.set(True)
                self.trigger_include_suffix_var.set(False)
                self.trigger_suffix_var.set(suffix_val if suffix_val else "")
        else:
            self.trigger_suffix_enable_var.set(False)
            self.trigger_include_suffix_var.set(False)
            self.trigger_suffix_var.set("")
        ex_val = triggers.get('exclude_suffix_filter')
        if ex_val:
            self.trigger_exclude_suffix_enable_var.set(True)
            self.trigger_exclude_suffix_var.set(ex_val)
        else:
            self.trigger_exclude_suffix_enable_var.set(False)
            self.trigger_exclude_suffix_var.set("")
        v_ex_val = triggers.get('video_exclude_suffix')
        if v_ex_val:
            self.trigger_video_exclude_enable_var.set(True)
            self.trigger_video_exclude_var.set(v_ex_val)
        else:
            self.trigger_video_exclude_enable_var.set(False)
            self.trigger_video_exclude_var.set("")
        self.trigger_duo_top_suffix_var.set(triggers.get('duo_top_suffix') or "")
        self.trigger_duo_bot_suffix_var.set(triggers.get('duo_bot_suffix') or "")
        _src_filter_val = triggers.get("source_hdr_filter", "any")
        self.trigger_source_hdr_filter_var.set(
            TRIGGER_SOURCE_HDR_FILTER_REVERSE.get(_src_filter_val, TRIGGER_SOURCE_HDR_FILTER_ANY))
        _src_orient_val = triggers.get("source_orientation_filter", "any")
        self.trigger_source_orient_filter_var.set(
            TRIGGER_SOURCE_ORIENT_REVERSE.get(_src_orient_val, TRIGGER_ORIENT_ANY))
        _bot_orient_val = triggers.get("duo_bot_orientation_filter", "any")
        self.trigger_duo_bot_orient_filter_var.set(
            TRIGGER_DUO_BOT_ORIENT_REVERSE.get(_bot_orient_val, TRIGGER_ORIENT_ANY))
        self.trigger_require_chapters_var.set(
            bool(triggers.get("require_chapters", DEFAULT_TRIGGER_REQUIRE_CHAPTERS)))
        self.output_suffix_override_var.set(preset['options'].get("output_suffix_override", ""))
        self.current_preset_var.set(preset_name)
        selected_indices = self.job_listbox.curselection()
        if selected_indices:
            for index in selected_indices:
                job = self.processing_jobs[index]
                new_options = copy.deepcopy(preset['options'])
                self._carry_over_job_title(job['options'], new_options)
                job['options'] = new_options
                job['preset_name'] = preset_name
                self._autofill_title_for_job(job, force=False)
                tag = job.get('display_tag', "")
                base_name = os.path.basename(job['video_path'])
                job['display_name'] = f"{base_name} {tag} [{preset_name}]".strip()
                self.job_listbox.delete(index)
                self.job_listbox.insert(index, job['display_name'])
                self.job_listbox.selection_set(index)
            self._refresh_title_var_from_selection()

    def apply_preset_settings_to_selected(self):
        selected_indices = self.job_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("Info", "No jobs selected.")
            return
        current_options = self.get_current_gui_options()
        preset_name = self.current_preset_var.get()
        for index in selected_indices:
            self._update_job_at_index(index, current_options, preset_name)
        messagebox.showinfo("Success", f"Applied settings to {len(selected_indices)} job(s).")

    def apply_preset_settings_to_all(self):
        if not self.processing_jobs:
            return
        current_options = self.get_current_gui_options()
        preset_name = self.current_preset_var.get()
        for index in range(len(self.processing_jobs)):
            self._update_job_at_index(index, current_options, preset_name)
        messagebox.showinfo("Success", f"Applied settings to all {len(self.processing_jobs)} job(s).")

    def _update_job_at_index(self, index, options, preset_name):
        job = self.processing_jobs[index]
        new_options = copy.deepcopy(options)
        self._carry_over_job_title(job['options'], new_options)
        job['options'] = new_options
        job['preset_name'] = preset_name
        self._autofill_title_for_job(job, force=False)
        tag = job.get('display_tag', "")
        if not tag:
            match = re.search(r'(.*) (\[.*\]) \[.*\]', job['display_name'])
            if match:
                tag = match.group(2)
        base_name = os.path.basename(job['video_path'])
        job['display_name'] = f"{base_name} {tag} [{preset_name}]".strip()
        self.job_listbox.delete(index)
        self.job_listbox.insert(index, job['display_name'])
        self.job_listbox.selection_set(index)

    def save_current_preset(self):
        name = self.current_preset_var.get()
        if not name:
            return
        self._save_preset_internal(name)

    def save_preset_as_new(self):
        curr_name = self.current_preset_var.get() or ""
        new_name = simpledialog.askstring("New Preset", "Enter name for new preset:", initialvalue=curr_name)
        if new_name:
            if new_name in self.preset_manager.get_preset_names():
                if not messagebox.askyesno("Overwrite?",
                                           f"Preset '{new_name}' already exists. Overwrite?"):
                    return
            self._save_preset_internal(new_name)
            self._update_preset_combo_list()
            self.current_preset_var.set(new_name)
            self.load_preset_to_gui(new_name)

    def _save_preset_internal(self, name):
        options = self.get_current_gui_options()
        mode = "Never"
        if self.trigger_video_always_var.get():
            mode = "Always (Clean/Backup)"
        elif self.trigger_video_fallback_var.get():
            mode = "Fallback (If No Subs)"
        on_no_sub = False
        on_clean_copy = False
        if mode in ("Always (Clean + Backup)", "Always (Clean/Backup)"):
            on_no_sub = True
            on_clean_copy = True
        elif mode in ("Only if No Subtitles (Fallback)", "Fallback (If No Subs)"):
            on_no_sub = True
            on_clean_copy = False
        triggers = {
            "video_trigger": mode, "on_no_sub": on_no_sub, "on_clean_copy_if_subs": on_clean_copy,
            "on_scan_subs": self.trigger_scan_subs_var.get(),
            "auto_detect_subs": self.trigger_autodetect_subs_var.get(),
            "suffix_filter": self.trigger_suffix_var.get() if (
                self.trigger_suffix_enable_var.get() or
                getattr(self, 'trigger_include_suffix_var', tk.BooleanVar(value=False)).get()) else None,
            "suffix_mode": ("restrict" if self.trigger_suffix_enable_var.get() else
                            "include" if getattr(self, 'trigger_include_suffix_var',
                                                 tk.BooleanVar(value=False)).get() else "all"),
            "exclude_suffix_filter": self.trigger_exclude_suffix_var.get().strip()
            if self.trigger_exclude_suffix_enable_var.get() else None,
            "video_exclude_suffix": self.trigger_video_exclude_var.get().strip()
            if self.trigger_video_exclude_enable_var.get() else None,
            "duo_top_suffix": self.trigger_duo_top_suffix_var.get().strip() or None,
            "duo_bot_suffix": self.trigger_duo_bot_suffix_var.get().strip() or None,
            "source_hdr_filter": TRIGGER_SOURCE_HDR_FILTER_LOOKUP.get(
                self.trigger_source_hdr_filter_var.get(), "any"),
            "source_orientation_filter": TRIGGER_SOURCE_ORIENT_LOOKUP.get(
                self.trigger_source_orient_filter_var.get(), "any"),
            "duo_bot_orientation_filter": TRIGGER_DUO_BOT_ORIENT_LOOKUP.get(
                self.trigger_duo_bot_orient_filter_var.get(), "any"),
            "require_chapters": bool(self.trigger_require_chapters_var.get()),
        }
        self.preset_manager.save_preset(name, options, triggers)
        for job in self.processing_jobs:
            if job.get("preset_name") == name:
                top_p = job["options"].get("hybrid_top_path", "")
                bot_p = job["options"].get("hybrid_bottom_path", "")
                mismatch = job["options"].get("_duo_color_mismatch", False)
                old_options = job["options"]
                job["options"] = copy.deepcopy(options)
                self._carry_over_job_title(old_options, job["options"])
                if top_p:
                    job["options"]["hybrid_top_path"] = top_p
                if bot_p:
                    job["options"]["hybrid_bottom_path"] = bot_p
                if mismatch:
                    job["options"]["_duo_color_mismatch"] = True
                self._autofill_title_for_job(job, force=False)
        messagebox.showinfo("Saved", f"Preset '{name}' saved successfully.")

    def create_new_preset(self):
        new_name = simpledialog.askstring("New Preset", "Enter name for new preset:")
        if not new_name:
            return
        if new_name in self.preset_manager.get_preset_names():
            messagebox.showerror("Error", f"Preset '{new_name}' already exists.")
            return
        defaults = self.preset_manager.get_default_presets()["Horizontal Clean"]
        self.preset_manager.save_preset(new_name, defaults['options'], defaults['triggers'])
        self._update_preset_combo_list()
        self.current_preset_var.set(new_name)
        self.load_preset_to_gui(new_name)
        messagebox.showinfo("Success", f"Created new preset '{new_name}' from defaults.")

    def rename_current_preset(self):
        old_name = self.current_preset_var.get()
        if not old_name:
            return
        new_name = simpledialog.askstring("Rename Preset",
                                          f"Enter new name for '{old_name}':", initialvalue=old_name)
        if not new_name or new_name == old_name:
            return
        if new_name in self.preset_manager.get_preset_names():
            messagebox.showerror("Error", f"Preset '{new_name}' already exists.")
            return
        if self.preset_manager.rename_preset(old_name, new_name):
            self._update_preset_combo_list()
            self.current_preset_var.set(new_name)
            messagebox.showinfo("Success", f"Renamed '{old_name}' to '{new_name}'.")
        else:
            messagebox.showerror("Error", "Failed to rename preset.")

    def delete_current_preset(self):
        name = self.current_preset_var.get()
        if not name:
            return
        if messagebox.askyesno("Delete Preset", f"Are you sure you want to delete '{name}'?"):
            self.preset_manager.delete_preset(name)
            self._update_preset_combo_list()
            remaining = self.preset_manager.get_preset_names()
            if remaining:
                self.current_preset_var.set(remaining[0])
                self.load_preset_to_gui(remaining[0])
            else:
                self.current_preset_var.set("")

    def process_added_files(self, file_paths):
        added = []
        already_queued = []
        for p in file_paths:
            p = os.path.abspath(p)
            if os.path.isdir(p):
                print(f"[INPUT] Scanning directory for video files: {p}")
                for root_dir, _, filenames in os.walk(p):
                    for filename in filenames:
                        if os.path.splitext(filename)[1].lower() in SUPPORTED_VIDEO_EXTS:
                            full_path = os.path.abspath(os.path.join(root_dir, filename))
                            if full_path not in self.input_files:
                                self.input_files.append(full_path)
                                added.append(full_path)
                            else:
                                already_queued.append(full_path)
            elif os.path.isfile(p):
                if os.path.splitext(p)[1].lower() in SUPPORTED_VIDEO_EXTS:
                    if p not in self.input_files:
                        self.input_files.append(p)
                        added.append(p)
                    else:
                        already_queued.append(p)
                else:
                    print(f"[INPUT] Ignored unsupported file extension: {p}")
        if added:
            print(f"[INPUT] Added {len(added)} new video file(s) to Input Queue:")
            for ap in added:
                print(f"  + {ap}")
        if already_queued:
            print(f"[INPUT] {len(already_queued)} file(s) were already in Input Queue:")
            for qp in already_queued:
                has_jobs = any(os.path.abspath(j.get('video_path', '')) == qp for j in self.processing_jobs)
                print(f"  = {qp} (existing jobs in queue: {has_jobs})")
                if not has_jobs and qp not in added:
                    added.append(qp)
        self.refresh_input_listbox()
        if added:
            self.promote_input_files_auto(only_for_paths=added)

    def refresh_input_listbox(self):
        search_term = self.input_filter_var.get().lower()
        inverse = self.input_filter_inverse_var.get()
        self.input_listbox.delete(0, tk.END)
        self.filtered_input_indices = []
        for i, video_path in enumerate(self.input_files):
            display_name = os.path.basename(video_path)
            show = True
            if search_term:
                match = search_term in display_name.lower()
                show = not match if inverse else match
            if show:
                self.input_listbox.insert(tk.END, display_name)
                self.filtered_input_indices.append(i)

    def promote_input_files_auto(self, only_for_paths=None):
        targets = only_for_paths if only_for_paths else self.input_files
        preset_names = self.preset_manager.get_preset_names()
        specific_suffix_filters = set()
        suffix_owners = {}
        active_preset_summaries = []
        for p_name in preset_names:
            p = self.preset_manager.get_preset(p_name)
            trig = p.get('triggers', {})
            s_filter = trig.get('suffix_filter')
            s_mode = trig.get('suffix_mode',
                              'restrict' if s_filter is not None else 'all')
            if s_filter and (s_mode == 'restrict' or s_mode == 'include'):
                for s in s_filter.split(','):
                    tok = s.strip()
                    if tok:
                        specific_suffix_filters.add(tok)
                        suffix_owners.setdefault(tok, []).append(p_name)
            elif s_filter == "" and s_mode == 'restrict':
                specific_suffix_filters.add("")
                suffix_owners.setdefault("", []).append(p_name)

            vt = trig.get("video_trigger")
            if not vt:
                t_no_sub = trig.get('on_no_sub', False)
                t_clean = trig.get('on_clean_copy_if_subs', False)
                if t_no_sub and t_clean:
                    vt = "Always (Clean/Backup)"
                elif t_no_sub and not t_clean:
                    vt = "Fallback (If No Subs)"
                else:
                    vt = "Never"
            scan_s = bool(trig.get('on_scan_subs', False))
            if vt != "Never" or scan_s:
                active_preset_summaries.append(
                    f"'{p_name}' [fmt={p['options'].get('output_format')}, "
                    f"source_hdr_filter={trig.get('source_hdr_filter', 'any')!r}, "
                    f"src_orient={trig.get('source_orientation_filter', 'any')!r}, "
                    f"bot_orient={trig.get('duo_bot_orientation_filter', 'any')!r}, "
                    f"require_chapters={bool(trig.get('require_chapters', False))}, "
                    f"video_trigger={vt!r}, video_exclude={trig.get('video_exclude_suffix')!r}, "
                    f"on_scan_subs={scan_s}, "
                    f"suffix_mode={s_mode!r}, suffix_filter={s_filter!r}, "
                    f"sub_exclude={trig.get('exclude_suffix_filter')!r}]"
                )

        print("\n" + "=" * 78)
        print(f"[AUTO-PROMOTE] Evaluating {len(targets)} video file(s) against {len(preset_names)} preset(s)...")
        print(f"  Globally claimed subtitle suffixes: {sorted(specific_suffix_filters)}")
        print(f"  Presets with active auto-triggers ({len(active_preset_summaries)}/{len(preset_names)}):")
        for summary_line in active_preset_summaries:
            print(f"    * {summary_line}")

        curr_gui_preset = self.current_preset_var.get() if hasattr(self, 'current_preset_var') else ""
        if curr_gui_preset and curr_gui_preset in preset_names:
            saved_p = self.preset_manager.get_preset(curr_gui_preset)
            saved_trig = saved_p.get('triggers', {}) if saved_p else {}
            gui_hdr_filter = TRIGGER_SOURCE_HDR_FILTER_LOOKUP.get(
                self.trigger_source_hdr_filter_var.get(), "any") if hasattr(self, 'trigger_source_hdr_filter_var') else "any"
            if gui_hdr_filter != saved_trig.get("source_hdr_filter", "any"):
                print(f"  [WARN] Unsaved GUI change detected on preset '{curr_gui_preset}': "
                      f"GUI source_hdr_filter is '{gui_hdr_filter}', but saved preset has "
                      f"'{saved_trig.get('source_hdr_filter', 'any')}'. Click 'Save Preset' to persist!")
            if hasattr(self, 'trigger_require_chapters_var'):
                gui_req_chap = bool(self.trigger_require_chapters_var.get())
                if gui_req_chap != bool(saved_trig.get("require_chapters", False)):
                    print(f"  [WARN] Unsaved GUI change detected on preset '{curr_gui_preset}': "
                          f"GUI require_chapters is {gui_req_chap}, but saved preset has "
                          f"{bool(saved_trig.get('require_chapters', False))}. Click 'Save Changes' to persist!")
            if hasattr(self, 'trigger_source_orient_filter_var'):
                gui_src_or = TRIGGER_SOURCE_ORIENT_LOOKUP.get(
                    self.trigger_source_orient_filter_var.get(), "any")
                if gui_src_or != saved_trig.get("source_orientation_filter", "any"):
                    print(f"  [WARN] Unsaved GUI change detected on preset '{curr_gui_preset}': "
                          f"GUI source_orientation_filter is '{gui_src_or}', but saved preset has "
                          f"'{saved_trig.get('source_orientation_filter', 'any')}'. Click 'Save Preset' to persist!")
            if hasattr(self, 'trigger_duo_bot_orient_filter_var'):
                gui_bot_or = TRIGGER_DUO_BOT_ORIENT_LOOKUP.get(
                    self.trigger_duo_bot_orient_filter_var.get(), "any")
                if gui_bot_or != saved_trig.get("duo_bot_orientation_filter", "any"):
                    print(f"  [WARN] Unsaved GUI change detected on preset '{curr_gui_preset}': "
                          f"GUI duo_bot_orientation_filter is '{gui_bot_or}', but saved preset has "
                          f"'{saved_trig.get('duo_bot_orientation_filter', 'any')}'. Click 'Save Preset' to persist!")
        print("=" * 78)

        files_processed_count = 0
        for idx_v, video_path in enumerate(targets, 1):
            video_path = os.path.abspath(video_path)
            if os.path.splitext(video_path)[1].lower() not in SUPPORTED_VIDEO_EXTS:
                continue
            video_basename = os.path.splitext(os.path.basename(video_path))[0]
            print(f"\n--- [VIDEO {idx_v}/{len(targets)}] {os.path.basename(video_path)} ---")
            print(f"  Path: {video_path}")
            _src_info = {}
            try:
                _src_info = get_video_info(video_path)
                _source_is_hdr = bool(_src_info.get("is_hdr", False))
                _source_orient = classify_video_orientation(_src_info)
                _hdr_reasons = _src_info.get("hdr_reasons") or []
                _hdr_label = (f"HDR ({', '.join(_hdr_reasons)})"
                              if _source_is_hdr else "SDR (no HDR transfer/primaries/matrix/side-data)")
                print(f"  [PROBE] {_src_info.get('width')}x{_src_info.get('height')} "
                      f"@ {_src_info.get('framerate', 0):.3f}fps | "
                      f"codec={_src_info.get('codec_name')} (tag={_src_info.get('codec_tag')!r}, "
                      f"pix_fmt={_src_info.get('pix_fmt')}, {_src_info.get('bit_depth')}-bit)")
                print(f"  [COLOR] primaries={_src_info.get('color_primaries')!r}, "
                      f"transfer={_src_info.get('color_transfer')!r}, "
                      f"matrix={_src_info.get('color_space')!r}, "
                      f"side_data={_src_info.get('side_data_types')}")
                print(f"  [DETECT] Dynamic Range => {_hdr_label}")
                print(f"  [DETECT] Orientation => {_source_orient} ({_src_info.get('width')}x{_src_info.get('height')})")
            except Exception as e:
                _source_is_hdr = False
                _source_orient = "unknown"
                print(f"  [PROBE ERROR] Failed to probe video info: {e} -> defaulting to SDR")

            default_detected_subs = self._detect_subtitles_for_video(video_path, verbose=True)
            _subs_cache = {("", ""): default_detected_subs}
            _bot_info_cache = {}
            if default_detected_subs:
                sub_summary = ", ".join(
                    f"{s['display_tag']} (suffix={s['suffix']!r})" for s in default_detected_subs
                )
                print(f"  [SUB-SUMMARY] {len(default_detected_subs)} subtitle(s) matched to '{video_basename}': {sub_summary}")
            else:
                print(f"  [SUB-SUMMARY] 0 subtitles matched to '{video_basename}'.")

            _video_chapters_checked = False
            _video_has_chapters = False
            video_jobs_added = 0
            for preset_name in preset_names:
                preset = self.preset_manager.get_preset(preset_name)
                triggers = preset['triggers']
                video_trigger = triggers.get("video_trigger")
                if not video_trigger:
                    t_no_sub = triggers.get('on_no_sub', False)
                    t_clean = triggers.get('on_clean_copy_if_subs', False)
                    if t_no_sub and t_clean:
                        video_trigger = "Always (Clean/Backup)"
                    elif t_no_sub and not t_clean:
                        video_trigger = "Fallback (If No Subs)"
                    else:
                        video_trigger = "Never"
                on_scan_subs = bool(triggers.get('on_scan_subs', False))
                is_active_preset = (video_trigger != "Never") or on_scan_subs
                is_curr_selected = (preset_name == curr_gui_preset)

                if not is_active_preset:
                    if is_curr_selected:
                        print(f"  [PRESET SKIP] '{preset_name}' (selected in GUI): "
                              f"auto-triggers are off (video_trigger='Never', on_scan_subs=False).")
                    continue

                _src_filter = triggers.get("source_hdr_filter", "any")
                if _src_filter == "sdr_only" and _source_is_hdr:
                    print(f"  [PRESET SKIP] '{preset_name}': source_hdr_filter is 'sdr_only', "
                          f"but '{os.path.basename(video_path)}' was detected as HDR.")
                    continue
                if _src_filter == "hdr_only" and not _source_is_hdr:
                    print(f"  [PRESET SKIP] '{preset_name}': source_hdr_filter is 'hdr_only', "
                          f"but '{os.path.basename(video_path)}' was detected as SDR.")
                    continue
                _src_orient_filter = triggers.get("source_orientation_filter") or "any"
                if _src_orient_filter != "any" and _source_orient != _src_orient_filter:
                    print(f"  [PRESET SKIP] '{preset_name}': source_orientation_filter is "
                          f"'{_src_orient_filter}', but '{os.path.basename(video_path)}' is "
                          f"'{_source_orient}' ({_src_info.get('width')}x{_src_info.get('height')}).")
                    continue
                if bool(triggers.get("require_chapters", False)):
                    if not _video_chapters_checked:
                        _chapters = get_video_chapters(video_path)
                        _video_chapters_checked = True
                        _video_has_chapters = len(_chapters) > 0
                        print(f"  [DETECT] Chapters => {len(_chapters)} chapter marker(s) found")
                    if not _video_has_chapters:
                        print(f"  [PRESET SKIP] '{preset_name}': require_chapters=True, "
                              f"but '{os.path.basename(video_path)}' has no chapter markers.")
                        continue
                is_hybrid_duo = preset['options'].get("orientation") == "hybrid-duo (dual source)"
                if is_hybrid_duo and not self._match_duo_top_suffix(video_basename, triggers):
                    _, expected_tops, _ = self._get_duo_pair_rules(triggers)
                    print(f"  [PRESET SKIP] '{preset_name}': hybrid-duo requires video basename "
                          f"ending in {'/'.join(expected_tops)} (got '{video_basename}').")
                    continue
                _bot_orient_filter = triggers.get("duo_bot_orientation_filter") or "any"
                if is_hybrid_duo and _bot_orient_filter != "any":
                    _bot_path = self._derive_duo_bot_path(video_path, triggers)
                    if not _bot_path or not os.path.exists(_bot_path):
                        print(f"  [PRESET SKIP] '{preset_name}': duo_bot_orientation_filter is "
                              f"'{_bot_orient_filter}', but paired bottom/right video was not found "
                              f"(expected '{os.path.basename(_bot_path) if _bot_path else ''}').")
                        continue
                    if _bot_path not in _bot_info_cache:
                        try:
                            _bi = get_video_info(_bot_path)
                            _bo = classify_video_orientation(_bi)
                            _bot_info_cache[_bot_path] = (_bi, _bo)
                            print(f"  [DETECT] Paired Duo Bot '{os.path.basename(_bot_path)}' => "
                                  f"{_bo} ({_bi.get('width')}x{_bi.get('height')})")
                        except Exception as e:
                            _bot_info_cache[_bot_path] = ({}, "unknown")
                            print(f"  [PROBE ERROR] Failed to probe paired Duo Bot '{_bot_path}': {e}")
                    _bot_info, _bot_orient = _bot_info_cache[_bot_path]
                    _bot_ok = True
                    if _bot_orient_filter in ("horizontal", "vertical", "square"):
                        _bot_ok = (_bot_orient == _bot_orient_filter)
                    elif _bot_orient_filter == "same_as_top":
                        _bot_ok = (_bot_orient != "unknown" and _bot_orient == _source_orient)
                    elif _bot_orient_filter == "diff_from_top":
                        _bot_ok = (_bot_orient != "unknown" and _source_orient != "unknown"
                                   and _bot_orient != _source_orient)
                    if not _bot_ok:
                        print(f"  [PRESET SKIP] '{preset_name}': duo_bot_orientation_filter is "
                              f"'{_bot_orient_filter}' (top='{_source_orient}'), but "
                              f"'{os.path.basename(_bot_path)}' is '{_bot_orient}' "
                              f"({_bot_info.get('width')}x{_bot_info.get('height')}).")
                        continue
                video_exclude = triggers.get('video_exclude_suffix')
                video_exclude_patterns = ([s.strip() for s in video_exclude.split(',') if s.strip()]
                                          if video_exclude else None)
                if video_exclude_patterns and self._matches_suffix_pattern(
                        {'suffix': '', 'basename': video_basename}, video_exclude_patterns, match_basename=True):
                    print(f"  [PRESET SKIP] '{preset_name}': video basename '{video_basename}' "
                          f"matched video_exclude_suffix={video_exclude_patterns}.")
                    continue

                _duo_key = (
                    (triggers.get("duo_top_suffix") or "").strip(),
                    (triggers.get("duo_bot_suffix") or "").strip(),
                )
                if _duo_key not in _subs_cache:
                    _subs_cache[_duo_key] = self._detect_subtitles_for_video(
                        video_path, verbose=False, triggers=triggers
                    )
                detected_subs = _subs_cache[_duo_key]

                exclude_suffix = triggers.get('exclude_suffix_filter')
                exclude_patterns = ([s.strip() for s in exclude_suffix.split(',') if s.strip()]
                                    if exclude_suffix else None)
                if exclude_patterns:
                    preset_detected_subs = []
                    for s in detected_subs:
                        if self._matches_suffix_pattern(s, exclude_patterns):
                            print(f"  [SUB-EXCLUDE] '{preset_name}': subtitle {s['display_tag']} "
                                  f"(suffix={s['suffix']!r}) excluded by exclude_suffix_filter={exclude_patterns}.")
                        else:
                            preset_detected_subs.append(s)
                else:
                    preset_detected_subs = detected_subs
                has_preset_subs = len(preset_detected_subs) > 0

                if video_trigger == "Always (Clean/Backup)":
                    print(f"  [PRESET MATCH] '{preset_name}': matched video_trigger='Always (Clean/Backup)' -> adding [No Subtitles] job.")
                    if self._create_job_entry(video_path, None, preset['options'],
                                              preset_name, "[No Subtitles]",
                                              allow_auto_detect_subs=False):
                        files_processed_count += 1
                        video_jobs_added += 1
                elif video_trigger == "Fallback (If No Subs)":
                    if not has_preset_subs:
                        print(f"  [PRESET MATCH] '{preset_name}': matched video_trigger='Fallback (If No Subs)' (0 subs) -> adding [No Subtitles] job.")
                        if self._create_job_entry(video_path, None, preset['options'],
                                                  preset_name, "[No Subtitles]",
                                                  allow_auto_detect_subs=False):
                            files_processed_count += 1
                            video_jobs_added += 1
                    elif not on_scan_subs:
                        print(f"  [PRESET SKIP] '{preset_name}': video_trigger='Fallback (If No Subs)' and on_scan_subs=False, "
                              f"but video has {len(preset_detected_subs)} subtitle(s).")

                if on_scan_subs:
                    filter_suffix = triggers.get('suffix_filter')
                    filter_mode = triggers.get('suffix_mode',
                                               'restrict' if filter_suffix is not None else 'all')
                    if not has_preset_subs:
                        print(f"  [PRESET SKIP] '{preset_name}': on_scan_subs=True (mode={filter_mode!r}, "
                              f"suffix_filter={filter_suffix!r}), but 0 usable subtitles were found for '{video_basename}'.")
                    else:
                        for sub in preset_detected_subs:
                            match = False
                            reject_reason = ""
                            if filter_mode == 'all' or (filter_mode == 'restrict' and filter_suffix is None):
                                is_claimed_specifically = False
                                claimed_by = []
                                for specific in specific_suffix_filters:
                                    if specific == "":
                                        if sub['suffix'] == "":
                                            is_claimed_specifically = True
                                            claimed_by.append(f"'' ({suffix_owners.get('', [])})")
                                    else:
                                        if self._matches_suffix_pattern(sub, [specific]):
                                            is_claimed_specifically = True
                                            claimed_by.append(f"{specific!r} ({suffix_owners.get(specific, [])})")
                                # A preset with no suffix list only takes the unsuffixed (Default)
                                # subtitle. Suffixed subtitles (e.g. '-cn') must be named explicitly
                                # by a preset's suffix filter to be used anywhere.
                                if sub['suffix'] != "":
                                    reject_reason = (f"mode='all' (no suffix list -> unsuffixed only), "
                                                     f"suffix {sub['suffix']!r} is not named by this preset")
                                elif not is_claimed_specifically:
                                    match = True
                                else:
                                    reject_reason = f"mode='all' (unclaimed only), but suffix {sub['suffix']!r} is claimed by {', '.join(claimed_by)}"
                            elif filter_mode == 'include':
                                is_specific_match = False
                                valid_patterns = [s.strip() for s in filter_suffix.split(',') if s.strip()] if filter_suffix else []
                                if valid_patterns and self._matches_suffix_pattern(sub, valid_patterns):
                                    is_specific_match = True
                                # Strict include: only subtitles whose suffix matches one of the
                                # listed patterns are accepted. Unclaimed suffixes (e.g. a stray
                                # '-cn' or the unsuffixed default) are NOT picked up as leftovers.
                                if is_specific_match:
                                    match = True
                                else:
                                    reject_reason = (f"mode='include' (patterns={valid_patterns}), "
                                                     f"suffix {sub['suffix']!r} did not match any listed pattern")
                            elif filter_mode == 'restrict':
                                if filter_suffix == "":
                                    if sub['suffix'] == "":
                                        match = True
                                    else:
                                        reject_reason = f"mode='restrict' (unsuffixed only), but subtitle has suffix {sub['suffix']!r}"
                                elif filter_suffix is not None:
                                    valid_patterns = [s.strip() for s in filter_suffix.split(',') if s.strip()]
                                    if self._matches_suffix_pattern(sub, valid_patterns):
                                        match = True
                                    else:
                                        reject_reason = f"mode='restrict' (patterns={valid_patterns}), subtitle suffix {sub['suffix']!r} did not match"
                            if match:
                                print(f"  [PRESET MATCH] '{preset_name}': subtitle {sub['display_tag']} "
                                      f"(suffix={sub['suffix']!r}) matched (mode={filter_mode!r}, filter={filter_suffix!r}).")
                                if self._create_job_entry(video_path, sub['path'], preset['options'],
                                                          preset_name, sub['display_tag']):
                                    files_processed_count += 1
                                    video_jobs_added += 1
                            else:
                                print(f"  [SUB-SKIP] '{preset_name}': subtitle {sub['display_tag']} "
                                      f"(suffix={sub['suffix']!r}) skipped -> {reject_reason}")
            if video_jobs_added == 0:
                print(f"  [RESULT] 0 jobs created for '{os.path.basename(video_path)}'.")
            else:
                print(f"  [RESULT] {video_jobs_added} job(s) created for '{os.path.basename(video_path)}'.")

        print("\n" + "=" * 78)
        print(f"[AUTO-PROMOTE DONE] Added {files_processed_count} job(s) across {len(targets)} video(s). "
              f"Total jobs in queue: {len(self.processing_jobs)}.")
        print("=" * 78 + "\n")
        if files_processed_count > 0 and not only_for_paths:
            self.update_status(f"Auto-added {files_processed_count} jobs from Input Queue.")

    def promote_input_files_manual(self):
        selected_indices = self.input_listbox.curselection()
        if not selected_indices:
            return
        preset_name = self.current_preset_var.get()
        if not preset_name:
            messagebox.showwarning("No Preset", "Please select a preset first.")
            return
        preset = self.preset_manager.get_preset(preset_name)
        if not preset:
            return
        triggers = preset.get('triggers', {})
        exclude_suffix = triggers.get('exclude_suffix_filter')
        exclude_patterns = [s.strip() for s in exclude_suffix.split(',') if s.strip()] if exclude_suffix else None
        suffix_val = triggers.get('suffix_filter')
        suffix_mode = triggers.get('suffix_mode', 'restrict' if suffix_val is not None else 'all')

        print(f"\n[MANUAL-ADD] Adding {len(selected_indices)} selected video(s) with preset '{preset_name}'...")
        for index in selected_indices:
            actual_index = self.filtered_input_indices[index]
            video_path = self.input_files[actual_index]
            if os.path.splitext(video_path)[1].lower() not in SUPPORTED_VIDEO_EXTS:
                continue
            detected_subs = self._detect_subtitles_for_video(video_path, verbose=True, triggers=triggers)
            if exclude_patterns:
                detected_subs = [s for s in detected_subs
                                 if not self._matches_suffix_pattern(s, exclude_patterns)]
            if suffix_val and suffix_mode in ('restrict', 'include'):
                valid_patterns = [s.strip() for s in suffix_val.split(',') if s.strip()]
                matching_subs = [s for s in detected_subs
                                 if self._matches_suffix_pattern(s, valid_patterns)]
                if matching_subs:
                    detected_subs = matching_subs
            preferred_sub = self._pick_preferred_subtitle(detected_subs)
            if preferred_sub:
                self._create_job_entry(video_path, preferred_sub["path"], preset['options'],
                                       preset_name, preferred_sub["display_tag"])
            else:
                self._create_job_entry(video_path, None, preset['options'],
                                       preset_name, "[No Subtitles]",
                                       allow_auto_detect_subs=False)
        self.update_status(f"Added {len(selected_indices)} jobs manually.")

    def remove_from_input_queue(self):
        selected_indices = list(self.input_listbox.curselection())
        selected_indices.sort(reverse=True)
        for index in selected_indices:
            actual_index = self.filtered_input_indices[index]
            del self.input_files[actual_index]
        self.refresh_input_listbox()

    def clear_input_queue(self):
        self.input_files.clear()
        self.input_filter_var.set("")
        self.refresh_input_listbox()

    def select_all_jobs(self):
        self.job_listbox.selection_set(0, tk.END)
        self.on_job_select(None)

    def clear_all_jobs(self):
        self.processing_jobs.clear()
        self.job_listbox.delete(0, tk.END)

    def remove_selected_jobs(self):
        for index in reversed(list(self.job_listbox.curselection())):
            del self.processing_jobs[index]
            self.job_listbox.delete(index)

    def _create_job_entry(self, video_path, subtitle_path, options, preset_name, display_tag, allow_auto_detect_subs=True):
        options = copy.deepcopy(options)
        orientation = options.get("orientation", DEFAULT_ORIENTATION)
        preset = self.preset_manager.get_preset(preset_name) if preset_name else None
        triggers = preset.get('triggers', {}) if preset else {}
        resolved_top = (self._resolve_to_top_sibling(video_path, triggers=triggers)
                        if orientation == "hybrid-duo (dual source)" else video_path)
        if subtitle_path is None and allow_auto_detect_subs:
            if triggers.get('auto_detect_subs'):
                detected_subs = self._detect_subtitles_for_video(resolved_top, triggers=triggers)
                exclude_suffix = triggers.get('exclude_suffix_filter')
                if exclude_suffix:
                    exclude_patterns = [s.strip() for s in exclude_suffix.split(',') if s.strip()]
                    detected_subs = [s for s in detected_subs
                                     if not self._matches_suffix_pattern(s, exclude_patterns)]
                suffix_val = triggers.get('suffix_filter')
                suffix_mode = triggers.get('suffix_mode', 'restrict' if suffix_val is not None else 'all')
                if suffix_val and suffix_mode in ('restrict', 'include'):
                    valid_patterns = [s.strip() for s in suffix_val.split(',') if s.strip()]
                    matching_subs = [s for s in detected_subs
                                     if self._matches_suffix_pattern(s, valid_patterns)]
                    if matching_subs:
                        detected_subs = matching_subs
                preferred = self._pick_preferred_subtitle(detected_subs)
                if preferred:
                    subtitle_path = preferred.get("path")
                    display_tag = preferred.get("display_tag", display_tag)

        # Populate all hash-tracked per-job options BEFORE computing get_job_hash()
        # so deduplication compares identical normalized states.
        if orientation == "hybrid-duo (dual source)":
            video_path = resolved_top
            if not options.get("hybrid_top_path"):
                options["hybrid_top_path"] = video_path
            if not options.get("hybrid_bottom_path"):
                bot_path = self._derive_duo_bot_path(video_path, triggers=triggers)
                if not os.path.exists(bot_path):
                    pairs, _, _ = self._get_duo_pair_rules(triggers)
                    bot_path_alt = video_path
                    for t, b in pairs:
                        bot_path_alt = bot_path_alt.replace(t, b)
                    if os.path.exists(bot_path_alt):
                        bot_path = bot_path_alt
                if os.path.exists(bot_path):
                    options["hybrid_bottom_path"] = bot_path

        if subtitle_path:
            overrides = options.get("language_font_overrides", {})
            for suffix, font in overrides.items():
                if subtitle_path.lower().endswith(f"{suffix}.srt") or subtitle_path.lower().endswith(f"{suffix}.ass"):
                    options["subtitle_font"] = font
                    break

        if options.get("output_format") == "hdr":
            if "hdr_embed_lut" not in options:
                options["hdr_embed_lut"] = DEFAULT_HDR_EMBED_LUT
            if not options.get("hdr_lut_file"):
                options["hdr_lut_file"] = DEFAULT_HDR_LUT_PATH
        elif options.get("output_format") == "sdr":
            if "hdr_to_sdr_lut" not in options:
                options["hdr_to_sdr_lut"] = DEFAULT_HDR_TO_SDR_LUT
            if not options.get("lut_file"):
                options["lut_file"] = DEFAULT_LUT_PATH

        new_job = {
            "job_id": f"job_{time.time()}_{len(self.processing_jobs)}_{preset_name}",
            "video_path": video_path,
            "subtitle_path": subtitle_path,
            "options": options,
            "preset_name": preset_name,
            "display_tag": display_tag,
        }
        self._autofill_title_for_job(new_job, force=False)

        new_job_hash = get_job_hash(options)
        for existing_job in self.processing_jobs:
            existing_orient = existing_job.get("options", {}).get("orientation", DEFAULT_ORIENTATION)
            existing_vid = (self._resolve_to_top_sibling(existing_job.get("video_path"))
                            if existing_orient == "hybrid-duo (dual source)"
                            else existing_job.get("video_path"))
            if (existing_vid == video_path
                    and get_job_hash(existing_job.get("options", {})) == new_job_hash
                    and existing_job.get("subtitle_path") == subtitle_path):
                print(f"[INFO] Skipping duplicate job for: "
                      f"{os.path.basename(video_path)} {display_tag} [{preset_name}]")
                return False

        if orientation == "hybrid-duo (dual source)":
            try:
                top_info = get_video_info(video_path)
                bot_path = options.get("hybrid_bottom_path", "")
                if bot_path and os.path.exists(bot_path):
                    bot_info = get_video_info(bot_path)
                    if top_info.get("color_transfer") != bot_info.get("color_transfer"):
                        options["_duo_color_mismatch"] = True
                        print(f"[WARN] Hybrid-duo color transfer mismatch: "
                              f"top={top_info.get('color_transfer')}, "
                              f"bottom={bot_info.get('color_transfer')}")
            except Exception as e:
                print(f"[WARN] Could not probe hybrid-duo pair: {e}")

        new_job["display_name"] = f"{os.path.basename(video_path)} {display_tag} [{preset_name}]"
        self.processing_jobs.append(new_job)
        self.job_listbox.insert(tk.END, new_job["display_name"])
        try:
            _j_info = get_video_info(video_path)
            _j_bot_info = (get_video_info(options["hybrid_bottom_path"])
                           if options.get("hybrid_bottom_path") and os.path.exists(options["hybrid_bottom_path"])
                           else None)
            _will_lut = _should_apply_hdr_to_sdr_lut(options, _j_info, _j_bot_info)
        except Exception:
            _will_lut = False
        _will_embed = _should_embed_hdr_lut(options)
        _sub_label = (os.path.basename(subtitle_path)
                      if subtitle_path and not str(subtitle_path).startswith("embedded:")
                      else (subtitle_path or "None"))
        print(f"    -> [JOB CREATED] #{len(self.processing_jobs)}: \"{new_job['display_name']}\" | "
              f"fmt={options.get('output_format')} ({options.get('video_codec')}, {options.get('resolution')}) | "
              f"sub={_sub_label} | HDR->SDR LUT={_will_lut} | Embed HDR LUT={_will_embed}")
        return True

    def _handle_listbox_empty_click(self, event, listbox):
        if listbox.size() > 0:
            index = listbox.nearest(event.y)
            bbox = listbox.bbox(index)
            if bbox:
                _, y, _, height = bbox
                if event.y > y + height:
                    listbox.selection_clear(0, tk.END)
                    listbox.event_generate("<<ListboxSelect>>")
                    return "break"
        return None

    def on_job_select(self, event=None):
        sel = self.job_listbox.curselection()
        if not sel:
            return
        active_idx = self.job_listbox.index(tk.ACTIVE)
        if active_idx not in sel:
            active_idx = sel[-1]
        selected_job = self.processing_jobs[active_idx]
        self._autofill_title_for_job(selected_job, force=False)
        preset_name = selected_job.get('preset_name')
        if preset_name and preset_name in self.preset_manager.get_preset_names():
            self.current_preset_var.set(preset_name)
            self.update_gui_from_job_options(selected_job)
            preset = self.preset_manager.get_preset(preset_name)
            if preset:
                triggers = preset['triggers']
                on_no_sub = triggers.get('on_no_sub', False)
                on_clean = triggers.get('on_clean_copy_if_subs', False)
                self.trigger_video_always_var.set(on_no_sub and on_clean)
                self.trigger_video_fallback_var.set(on_no_sub and not on_clean)
                self.trigger_scan_subs_var.set(triggers.get('on_scan_subs', False))
                self.trigger_autodetect_subs_var.set(triggers.get('auto_detect_subs', False))
                suffix_val = triggers.get('suffix_filter')
                suffix_mode = triggers.get('suffix_mode',
                                           'restrict' if suffix_val is not None else 'all')
                if suffix_val is not None or suffix_mode != 'all':
                    if suffix_mode == 'include':
                        self.trigger_include_suffix_var.set(True)
                        self.trigger_suffix_enable_var.set(False)
                        self.trigger_suffix_var.set(suffix_val if suffix_val else "")
                    elif suffix_mode == 'restrict' or suffix_val is not None:
                        self.trigger_suffix_enable_var.set(True)
                        self.trigger_include_suffix_var.set(False)
                        self.trigger_suffix_var.set(suffix_val if suffix_val else "")
                else:
                    self.trigger_suffix_enable_var.set(False)
                    self.trigger_include_suffix_var.set(False)
                    self.trigger_suffix_var.set("")
                ex_val = triggers.get('exclude_suffix_filter')
                if hasattr(self, 'trigger_exclude_suffix_enable_var'):
                    self.trigger_exclude_suffix_enable_var.set(bool(ex_val))
                if hasattr(self, 'trigger_exclude_suffix_var'):
                    self.trigger_exclude_suffix_var.set(ex_val if ex_val else "")
                v_ex_val = triggers.get('video_exclude_suffix')
                if hasattr(self, 'trigger_video_exclude_enable_var'):
                    self.trigger_video_exclude_enable_var.set(bool(v_ex_val))
                if hasattr(self, 'trigger_video_exclude_var'):
                    self.trigger_video_exclude_var.set(v_ex_val if v_ex_val else "")
                if hasattr(self, 'trigger_duo_top_suffix_var'):
                    self.trigger_duo_top_suffix_var.set(triggers.get('duo_top_suffix') or "")
                if hasattr(self, 'trigger_duo_bot_suffix_var'):
                    self.trigger_duo_bot_suffix_var.set(triggers.get('duo_bot_suffix') or "")
                _src_filter_val = triggers.get("source_hdr_filter", "any")
                if hasattr(self, 'trigger_source_hdr_filter_var'):
                    self.trigger_source_hdr_filter_var.set(
                        TRIGGER_SOURCE_HDR_FILTER_REVERSE.get(
                            _src_filter_val, TRIGGER_SOURCE_HDR_FILTER_ANY))
                if hasattr(self, 'trigger_source_orient_filter_var'):
                    self.trigger_source_orient_filter_var.set(
                        TRIGGER_SOURCE_ORIENT_REVERSE.get(
                            triggers.get("source_orientation_filter", "any"), TRIGGER_ORIENT_ANY))
                if hasattr(self, 'trigger_duo_bot_orient_filter_var'):
                    self.trigger_duo_bot_orient_filter_var.set(
                        TRIGGER_DUO_BOT_ORIENT_REVERSE.get(
                            triggers.get("duo_bot_orientation_filter", "any"), TRIGGER_ORIENT_ANY))
                if hasattr(self, 'trigger_require_chapters_var'):
                    self.trigger_require_chapters_var.set(
                        bool(triggers.get("require_chapters", DEFAULT_TRIGGER_REQUIRE_CHAPTERS)))
        else:
            self.current_preset_var.set("")
            self.update_gui_from_job_options(selected_job)
            self.trigger_video_always_var.set(False)
            self.trigger_video_fallback_var.set(False)
            self.trigger_scan_subs_var.set(False)
            self.trigger_autodetect_subs_var.set(False)
            self.trigger_suffix_enable_var.set(False)
            if hasattr(self, 'trigger_include_suffix_var'):
                self.trigger_include_suffix_var.set(False)
            self.trigger_suffix_var.set("")
            if hasattr(self, 'trigger_exclude_suffix_enable_var'):
                self.trigger_exclude_suffix_enable_var.set(False)
            if hasattr(self, 'trigger_exclude_suffix_var'):
                self.trigger_exclude_suffix_var.set("")
            if hasattr(self, 'trigger_video_exclude_enable_var'):
                self.trigger_video_exclude_enable_var.set(False)
            if hasattr(self, 'trigger_video_exclude_var'):
                self.trigger_video_exclude_var.set("")
            if hasattr(self, 'trigger_duo_top_suffix_var'):
                self.trigger_duo_top_suffix_var.set("")
            if hasattr(self, 'trigger_duo_bot_suffix_var'):
                self.trigger_duo_bot_suffix_var.set("")
            if hasattr(self, 'trigger_source_hdr_filter_var'):
                self.trigger_source_hdr_filter_var.set(TRIGGER_SOURCE_HDR_FILTER_ANY)
            if hasattr(self, 'trigger_source_orient_filter_var'):
                self.trigger_source_orient_filter_var.set(TRIGGER_ORIENT_ANY)
            if hasattr(self, 'trigger_duo_bot_orient_filter_var'):
                self.trigger_duo_bot_orient_filter_var.set(TRIGGER_ORIENT_ANY)
            if hasattr(self, 'trigger_require_chapters_var'):
                self.trigger_require_chapters_var.set(False)
        self._suppress_subtitle_path_trace = True
        self.subtitle_path_var.set(selected_job.get('subtitle_path') or "")
        self._suppress_subtitle_path_trace = False

    def update_gui_from_job_options(self, job):
        options = job['options']
        self._is_loading_job_to_gui = True
        self.output_mode_var.set(options.get("output_mode", self.output_mode))
        self.output_mode = self.output_mode_var.get()
        self.resolution_var.set(options.get("resolution", DEFAULT_RESOLUTION))
        self.encoder_backend_var.set(options.get("encoder_backend", DEFAULT_ENCODER_BACKEND))
        self.upscale_algo_var.set(options.get("upscale_algo", DEFAULT_UPSCALE_ALGO))
        self.output_format_var.set(options.get("output_format", DEFAULT_OUTPUT_FORMAT))
        self.video_codec_var.set(options.get("video_codec", DEFAULT_VIDEO_CODEC))
        # PATCHED: set backend before upscale_algo in update_gui_from_job_options
        self.nvenc_nvvfx_denoise_var.set(options.get("nvenc_nvvfx_denoise", DEFAULT_NVENC_NVVFX_DENOISE))
        self.nvenc_nvvfx_denoise_strength_var.set(options.get("nvenc_nvvfx_denoise_strength", DEFAULT_NVENC_NVVFX_DENOISE_STRENGTH))

        self.nvenc_denoise_knn_var.set(options.get("nvenc_denoise_knn", DEFAULT_NVENC_DENOISE_KNN))
        self.nvenc_denoise_knn_radius_var.set(options.get("nvenc_denoise_knn_radius", DEFAULT_NVENC_DENOISE_KNN_RADIUS))
        self.nvenc_denoise_knn_strength_var.set(options.get("nvenc_denoise_knn_strength", DEFAULT_NVENC_DENOISE_KNN_STRENGTH))
        self.nvenc_denoise_knn_lerp_var.set(options.get("nvenc_denoise_knn_lerp", DEFAULT_NVENC_DENOISE_KNN_LERP))
        self.nvenc_denoise_knn_th_lerp_var.set(options.get("nvenc_denoise_knn_th_lerp", DEFAULT_NVENC_DENOISE_KNN_TH_LERP))

        self.nvenc_denoise_pmd_var.set(options.get("nvenc_denoise_pmd", DEFAULT_NVENC_DENOISE_PMD))
        self.nvenc_denoise_pmd_apply_count_var.set(options.get("nvenc_denoise_pmd_apply_count", DEFAULT_NVENC_DENOISE_PMD_APPLY_COUNT))
        self.nvenc_denoise_pmd_strength_var.set(options.get("nvenc_denoise_pmd_strength", DEFAULT_NVENC_DENOISE_PMD_STRENGTH))
        self.nvenc_denoise_pmd_threshold_var.set(options.get("nvenc_denoise_pmd_threshold", DEFAULT_NVENC_DENOISE_PMD_THRESHOLD))

        self.nvenc_denoise_nlmeans_var.set(options.get("nvenc_denoise_nlmeans", DEFAULT_NVENC_DENOISE_NLMEANS))
        self.nvenc_denoise_nlmeans_sigma_var.set(options.get("nvenc_denoise_nlmeans_sigma", DEFAULT_NVENC_DENOISE_NLMEANS_SIGMA))
        self.nvenc_denoise_nlmeans_h_var.set(options.get("nvenc_denoise_nlmeans_h", DEFAULT_NVENC_DENOISE_NLMEANS_H))

        self.nvenc_denoise_dct_var.set(options.get("nvenc_denoise_dct", DEFAULT_NVENC_DENOISE_DCT))
        self.nvenc_denoise_dct_step_var.set(options.get("nvenc_denoise_dct_step", DEFAULT_NVENC_DENOISE_DCT_STEP))
        self.nvenc_denoise_dct_sigma_var.set(options.get("nvenc_denoise_dct_sigma", DEFAULT_NVENC_DENOISE_DCT_SIGMA))

        self.nvenc_denoise_fft3d_var.set(options.get("nvenc_denoise_fft3d", DEFAULT_NVENC_DENOISE_FFT3D))
        self.nvenc_denoise_fft3d_sigma_var.set(options.get("nvenc_denoise_fft3d_sigma", DEFAULT_NVENC_DENOISE_FFT3D_SIGMA))
        self.nvenc_denoise_fft3d_amount_var.set(options.get("nvenc_denoise_fft3d_amount", DEFAULT_NVENC_DENOISE_FFT3D_AMOUNT))

        self.nvenc_denoise_conv3d_var.set(options.get("nvenc_denoise_conv3d", DEFAULT_NVENC_DENOISE_CONV3D))
        self.nvenc_denoise_conv3d_matrix_var.set(options.get("nvenc_denoise_conv3d_matrix", DEFAULT_NVENC_DENOISE_CONV3D_MATRIX))
        self.nvenc_denoise_conv3d_fast_var.set(options.get("nvenc_denoise_conv3d_fast", DEFAULT_NVENC_DENOISE_CONV3D_FAST))

        self.nvenc_superres_mode_var.set(options.get("nvenc_superres_mode", DEFAULT_NVENC_SUPERRES_MODE))
        self._sync_superres_mode_display()
        # v8.59: a stored strength means the option was explicitly set, so
        # reflect that in the Specify checkbox and entry state.
        self.nvenc_superres_strength_var.set(
            options.get("nvenc_superres_strength", DEFAULT_NVENC_SUPERRES_STRENGTH))
        self.nvenc_superres_strength_specify_var.set(
            str(self.nvenc_superres_strength_var.get() or "").strip() != "")
        self.multi_stage_superres_var.set(
            options.get("multi_stage_superres", DEFAULT_MULTI_STAGE_SUPERRES))
        self.stage1_upscale_algo_var.set(
            options.get("stage1_upscale_algo", DEFAULT_STAGE_UPSCALE_ALGO))
        self.stage1_upscale_level_var.set(
            options.get("stage1_upscale_level", DEFAULT_STAGE_UPSCALE_LEVEL))
        self.stage1_upscale_strength_var.set(
            options.get("stage1_upscale_strength", DEFAULT_STAGE_UPSCALE_STRENGTH))
        self.stage1_upscale_strength_specify_var.set(
            str(self.stage1_upscale_strength_var.get() or "").strip()
            not in ("", STAGE_UPSCALE_INHERIT))
        self.stage2_upscale_algo_var.set(
            options.get("stage2_upscale_algo", DEFAULT_STAGE_UPSCALE_ALGO))
        self.stage2_upscale_level_var.set(
            options.get("stage2_upscale_level", DEFAULT_STAGE_UPSCALE_LEVEL))
        self.stage2_upscale_strength_var.set(
            options.get("stage2_upscale_strength", DEFAULT_STAGE_UPSCALE_STRENGTH))
        self.stage2_upscale_strength_specify_var.set(
            str(self.stage2_upscale_strength_var.get() or "").strip()
            not in ("", STAGE_UPSCALE_INHERIT))
        self._sync_superres_strength_controls()
        self.nvenc_ngx_vsr_quality_var.set(options.get("nvenc_ngx_vsr_quality", DEFAULT_NVENC_NGX_VSR_QUALITY))
        # v8.59: the loaded value is the bare number; show its meaning.
        self._sync_ngx_quality_display()
        self.chroma_subsampling_var.set(
            _normalize_chroma_code(options.get("chroma_subsampling", DEFAULT_CHROMA_SUBSAMPLING)))
        self.color_preset_sdr_var.set(options.get("color_preset_sdr", DEFAULT_COLOR_PRESET_SDR))
        self.color_preset_hdr_var.set(options.get("color_preset_hdr", DEFAULT_COLOR_PRESET_HDR))
        self.hdr_master_display_var.set(options.get("hdr_master_display", DEFAULT_HDR_MASTER_DISPLAY))
        self.hdr_max_cll_var.set(options.get("hdr_max_cll", DEFAULT_HDR_MAX_CLL))
        self.hdr_to_sdr_lut_var.set(options.get("hdr_to_sdr_lut", DEFAULT_HDR_TO_SDR_LUT))
        self.hdr_embed_lut_var.set(options.get("hdr_embed_lut", DEFAULT_HDR_EMBED_LUT))
        self.hdr_lut_file_var.set(options.get("hdr_lut_file", DEFAULT_HDR_LUT_PATH))
        self._sync_hdr_embed_lut_ui()
        self._sync_hdr_to_sdr_lut_ui()
        self.dovi_mastering_id_var.set(options.get("dovi_mastering_id", DEFAULT_DOVI_MASTERING_ID))
        self.dovi_analysis_tuning_var.set(options.get("dovi_analysis_tuning", DEFAULT_DOVI_ANALYSIS_TUNING))
        self.dovi_keep_xml_var.set(options.get("dovi_keep_xml", DEFAULT_DOVI_KEEP_XML))
        self.sdr_to_hdr_var.set(options.get("sdr_to_hdr", DEFAULT_SDR_TO_HDR))
        self.truehdr_pipeline_var.set(options.get("truehdr_pipeline", DEFAULT_TRUEHDR_PIPELINE))
        self.sdr_to_hdr_res_var.set(
            options.get("sdr_to_hdr_working_res", DEFAULT_SDR_TO_HDR_WORKING_RES))
        self.truehdr_contrast_var.set(
            options.get("truehdr_contrast", DEFAULT_TRUEHDR_CONTRAST))
        self.truehdr_saturation_var.set(
            options.get("truehdr_saturation", DEFAULT_TRUEHDR_SATURATION))
        self.truehdr_middlegray_var.set(
            options.get("truehdr_middlegray", DEFAULT_TRUEHDR_MIDDLEGRAY))
        mode = options.get("subfolder_mode")
        if not mode:
            if options.get("group_by_resolution"):
                mode = "resolution"
            elif options.get("output_to_subfolders"):
                mode = "format_layout"
            elif options.get("group_by_preset") and not options.get("group_by_video"):
                mode = "preset"
            elif options.get("group_by_video") and not options.get("group_by_preset"):
                mode = "video"
            else:
                mode = "none"
        self.subfolder_mode_var.set(SUBFOLDER_MODE_DISPLAY_MAP.get(mode, SUBFOLDER_MODE_DISPLAY_MAP["none"]))
        self.output_subfolders_var.set(mode == "format_layout")
        self.group_by_resolution_var.set(mode == "resolution")
        self.output_subfolder_by_subtitle_var.set(
            options.get("output_subfolder_by_subtitle", DEFAULT_SUBFOLDER_BY_SUBTITLE))
        self.group_by_preset_var.set(options.get("group_by_preset", DEFAULT_GROUP_BY_PRESET))
        self.group_by_video_var.set(options.get("group_by_video", DEFAULT_GROUP_BY_VIDEO))
        self.group_by_dr_var.set(options.get("group_by_dr", DEFAULT_GROUP_BY_DR))
        self.group_by_language_var.set(options.get("group_by_language", DEFAULT_GROUP_BY_LANGUAGE))
        self.subfolder_override_var.set(options.get("subfolder_override", DEFAULT_SUBFOLDER_OVERRIDE))
        self._update_subfolder_modifier_states()
        self.render_by_chapters_var.set(options.get("render_by_chapters", DEFAULT_RENDER_BY_CHAPTERS))
        self.split_subtitles_by_chapter_var.set(
            options.get("split_subtitles_by_chapter", DEFAULT_SPLIT_SUBTITLES_BY_CHAPTER))
        self.split_json_by_chapter_var.set(
            options.get("split_json_by_chapter", DEFAULT_SPLIT_JSON_BY_CHAPTER))
        self.chapter_json_suffix_var.set(
            options.get("chapter_json_suffix", DEFAULT_CHAPTER_JSON_SUFFIX))
        self.chapter_metadata_json_path_var.set(
            options.get("chapter_metadata_json_path", DEFAULT_CHAPTER_METADATA_JSON_PATH))
        raw_orientation = options.get("orientation", DEFAULT_ORIENTATION)
        if raw_orientation == "vertical":
            self.merged_aspect_var.set(
                options.get("merged_aspect", options.get("vertical_aspect", DEFAULT_VERTICAL_ASPECT)))
            self.orientation_var.set("horizontal + vertical")
        elif raw_orientation == "horizontal":
            self.merged_aspect_var.set(
                options.get("merged_aspect", options.get("horizontal_aspect", DEFAULT_HORIZONTAL_ASPECT)))
            self.orientation_var.set("horizontal + vertical")
        else:
            self.merged_aspect_var.set(
                options.get("merged_aspect", options.get("horizontal_aspect", DEFAULT_HORIZONTAL_ASPECT)))
            self.orientation_var.set(raw_orientation)
        legacy_mode = options.get("aspect_mode", DEFAULT_ASPECT_MODE)
        if legacy_mode in ["blur", "pixelate", "ambient"]:
            self.aspect_mode_var.set("pad")
            self.aspect_blur_var.set(legacy_mode == "blur" or options.get("aspect_blur", False))
            self.aspect_pixelate_var.set(legacy_mode == "pixelate" or options.get("aspect_pixelate", False))
            self.aspect_ambient_var.set(legacy_mode == "ambient" or options.get("aspect_ambient", False))
        else:
            self.aspect_mode_var.set(legacy_mode)
            self.aspect_blur_var.set(options.get("aspect_blur", False))
            self.aspect_pixelate_var.set(options.get("aspect_pixelate", False))
            self.aspect_ambient_var.set(options.get("aspect_ambient", False))
        self.pad_color_var.set(options.get("pad_color", DEFAULT_PAD_COLOR))
        self.video_offset_x_var.set(options.get("video_offset_x", DEFAULT_VIDEO_OFFSET_X))
        self.video_offset_y_var.set(options.get("video_offset_y", DEFAULT_VIDEO_OFFSET_Y))
        self.video_offset_units_var.set(
            options.get("video_offset_units", DEFAULT_VIDEO_OFFSET_UNITS))
        self.pixelate_multiplier_var.set(options.get("pixelate_multiplier", DEFAULT_PIXELATE_MULTIPLIER))
        self.ambient_spread_var.set(options.get("ambient_spread", DEFAULT_AMBIENT_SPREAD))
        self.pixelate_brightness_var.set(options.get("pixelate_brightness", DEFAULT_PIXELATE_BRIGHTNESS))
        self.pixelate_saturation_var.set(options.get("pixelate_saturation", DEFAULT_PIXELATE_SATURATION))
        self.blur_sigma_var.set(options.get("blur_sigma", DEFAULT_BLUR_SIGMA))
        self.blur_steps_var.set(options.get("blur_steps", DEFAULT_BLUR_STEPS))
        self.ambient_engine_var.set(options.get("ambient_engine", DEFAULT_AMBIENT_ENGINE))
        self.horizontal_aspect_var.set(options.get("horizontal_aspect", DEFAULT_HORIZONTAL_ASPECT))
        self.vertical_aspect_var.set(options.get("vertical_aspect", DEFAULT_VERTICAL_ASPECT))
        self.fruc_var.set(options.get("fruc", DEFAULT_FRUC))
        self.fruc_fps_var.set(options.get("fruc_fps", DEFAULT_FRUC_FPS))
        self._on_merged_aspect_change(self.merged_aspect_var.get())
        self.generate_log_var.set(options.get("generate_log", False))
        self.close_gui_var.set(options.get("close_gui_on_processing", False))
        if not getattr(self, "_hibernate_user_set", False) and options.get("hibernate_when_done", False):
            self.hibernate_when_done_var.set(True)
        self.burn_subtitles_var.set(options.get("burn_subtitles", DEFAULT_BURN_SUBTITLES))
        self.override_bitrate_var.set(options.get("override_bitrate", False))
        self.manual_bitrate_var.set(options.get("manual_bitrate", "0"))
        self.use_dynaudnorm_var.set(options.get("use_dynaudnorm", DEFAULT_USE_DYNAUDNORM))
        self.dyn_frame_len_var.set(options.get("dyn_frame_len", DEFAULT_DYNAUDNORM_FRAME_LEN))
        self.dyn_gauss_win_var.set(options.get("dyn_gauss_win", DEFAULT_DYNAUDNORM_GAUSS_WIN))
        self.dyn_peak_var.set(options.get("dyn_peak", DEFAULT_DYNAUDNORM_PEAK))
        self.dyn_max_gain_var.set(options.get("dyn_max_gain", DEFAULT_DYNAUDNORM_MAX_GAIN))
        self.use_loudness_war_var.set(options.get("use_loudness_war", DEFAULT_USE_LOUDNESS_WAR))
        self.comp_threshold_var.set(options.get("comp_threshold", DEFAULT_COMPRESSOR_THRESHOLD))
        self.comp_ratio_var.set(options.get("comp_ratio", DEFAULT_COMPRESSOR_RATIO))
        self.comp_attack_var.set(options.get("comp_attack", DEFAULT_COMPRESSOR_ATTACK))
        self.comp_release_var.set(options.get("comp_release", DEFAULT_COMPRESSOR_RELEASE))
        self.comp_makeup_var.set(options.get("comp_makeup", DEFAULT_COMPRESSOR_MAKEUP))
        self.limit_limit_var.set(options.get("limit_limit", DEFAULT_LIMITER_LIMIT))
        self.measure_loudness_var.set(options.get("measure_loudness", DEFAULT_MEASURE_LOUDNESS))
        # === v8.25 ===
        self.loudness_apply_mono_var.set(
            options.get("loudness_apply_mono", DEFAULT_LOUDNESS_APPLY_MONO))
        self.loudness_apply_stereo_var.set(
            options.get("loudness_apply_stereo", DEFAULT_LOUDNESS_APPLY_STEREO))
        self.loudness_apply_surround_51_var.set(
            options.get("loudness_apply_surround_51", DEFAULT_LOUDNESS_APPLY_SURROUND_51))
        self.loudness_apply_eclipsa_var.set(
            options.get("loudness_apply_eclipsa", DEFAULT_LOUDNESS_APPLY_ECLIPSA))
        self.normalize_audio_var.set(options.get("normalize_audio", DEFAULT_NORMALIZE_AUDIO))
        self.loudness_target_var.set(options.get("loudness_target", DEFAULT_LOUDNESS_TARGET))
        self.loudness_range_var.set(options.get("loudness_range", DEFAULT_LOUDNESS_RANGE))
        self.true_peak_var.set(options.get("true_peak", DEFAULT_TRUE_PEAK))
        self.sofa_file_var.set(options.get("sofa_file") or DEFAULT_SOFA_PATH)
        self.sofa_gain_var.set(options.get("sofa_gain", DEFAULT_SOFA_GAIN))
        self.sofa_normalize_var.set(options.get("sofa_normalize", DEFAULT_SOFA_NORMALIZE))
        self.sofa_limiter_var.set(options.get("sofa_limiter", DEFAULT_SOFA_LIMITER))
        self.sofa_limiter_limit_var.set(options.get("sofa_limiter_limit", DEFAULT_SOFA_LIMITER_LIMIT))
        spk_str = options.get("sofa_speakers") or DEFAULT_SOFA_SPEAKERS
        spk = self._parse_sofa_speakers(spk_str)
        for name in SOFA_SPEAKER_ORDER:
            default = self._sofa_speaker_defaults.get(name, DEFAULT_SOFA_SPEAKER_AZIMUTHS[name])
            self.sofa_spk_vars[name].set(spk.get(name, default))
        target_code = options.get("audio_delivery_target", DEFAULT_DELIVERY_TARGET)
        self.audio_delivery_target_var.set(
            DELIVERY_TARGET_REVERSE.get(target_code, DELIVERY_TARGET_CUSTOM))
        self.hybrid_layout_var.set(options.get("hybrid_layout", DEFAULT_HYBRID_LAYOUT))
        self.hybrid_swap_sources_var.set(
            options.get("hybrid_swap_sources", DEFAULT_HYBRID_SWAP_SOURCES))
        self.hybrid_block_offset_units_var.set(
            options.get("hybrid_block_offset_units",
                        DEFAULT_HYBRID_BLOCK_OFFSET_UNITS))
        self.hybrid_top_aspect_var.set(options.get("hybrid_top_aspect", "16:9"))
        self.hybrid_top_mode_var.set(
            options.get("hybrid_top_mode", DEFAULT_HYBRID_TOP_MODE))
        self.hybrid_top_offset_x_var.set(
            options.get("hybrid_top_offset_x", DEFAULT_HYBRID_TOP_OFFSET_X))
        self.hybrid_top_offset_y_var.set(
            options.get("hybrid_top_offset_y", DEFAULT_HYBRID_TOP_OFFSET_Y))
        self.hybrid_top_zoom_var.set(
            options.get("hybrid_top_zoom", DEFAULT_HYBRID_TOP_ZOOM))
        self.hybrid_top_pad_color_var.set(
            options.get("hybrid_top_pad_color", DEFAULT_HYBRID_TOP_PAD_COLOR))
        self.hybrid_top_path_var.set(options.get("hybrid_top_path", ""))
        self.hybrid_bottom_aspect_var.set(options.get("hybrid_bottom_aspect", "4:5"))
        self._sync_hybrid_aspect_ui()
        self.hybrid_bottom_mode_var.set(
            options.get("hybrid_bottom_mode", DEFAULT_HYBRID_BOTTOM_MODE))
        self.hybrid_bottom_offset_x_var.set(
            options.get("hybrid_bottom_offset_x", DEFAULT_HYBRID_BOTTOM_OFFSET_X))
        self.hybrid_bottom_offset_y_var.set(
            options.get("hybrid_bottom_offset_y", DEFAULT_HYBRID_BOTTOM_OFFSET_Y))
        self.hybrid_bottom_zoom_var.set(
            options.get("hybrid_bottom_zoom", DEFAULT_HYBRID_BOTTOM_ZOOM))
        self.hybrid_bottom_pad_color_var.set(
            options.get("hybrid_bottom_pad_color", DEFAULT_HYBRID_BOTTOM_PAD_COLOR))
        self.hybrid_composite_pad_var.set(
            options.get("hybrid_composite_pad", DEFAULT_HYBRID_COMPOSITE_PAD))
        self.hybrid_composite_pad_color_var.set(
            options.get("hybrid_composite_pad_color", DEFAULT_HYBRID_COMPOSITE_PAD_COLOR))
        self.hybrid_composite_pad_anchor_var.set(
            options.get("hybrid_composite_pad_anchor", DEFAULT_HYBRID_COMPOSITE_PAD_ANCHOR))
        self.hybrid_composite_offset_x_var.set(
            options.get("hybrid_composite_offset_x", DEFAULT_HYBRID_COMPOSITE_OFFSET_X))
        self.hybrid_composite_offset_y_var.set(
            options.get("hybrid_composite_offset_y", DEFAULT_HYBRID_COMPOSITE_OFFSET_Y))
        self.hybrid_composite_offset_units_var.set(
            options.get("hybrid_composite_offset_units",
                        DEFAULT_HYBRID_COMPOSITE_OFFSET_UNITS))
        if hasattr(self, "composite_pad_swatch"):
            self.composite_pad_swatch.config(
                bg=self.hybrid_composite_pad_color_var.get())
        self.hybrid_bottom_path_var.set(options.get("hybrid_bottom_path", ""))
        self.hybrid_top_suffix_var.set(options.get("hybrid_top_suffix", "-top"))
        self.hybrid_bot_suffix_var.set(options.get("hybrid_bot_suffix", "-bot"))
        self._update_hybrid_ui_labels()
        self.subtitle_font_var.set(options.get("subtitle_font", DEFAULT_SUBTITLE_FONT))
        self.language_font_overrides = options.get("language_font_overrides", copy.deepcopy(DEFAULT_LANGUAGE_FONT_OVERRIDES))
        self.subtitle_font_size_var.set(options.get("subtitle_font_size", DEFAULT_SUBTITLE_FONT_SIZE))
        self.subtitle_spacing_var.set(options.get("subtitle_spacing", DEFAULT_SUBTITLE_SPACING))
        self.subtitle_line_spacing_var.set(options.get("subtitle_line_spacing", DEFAULT_SUBTITLE_LINE_SPACING))
        self.subtitle_alignment_var.set(options.get("subtitle_alignment", DEFAULT_SUBTITLE_ALIGNMENT))
        self.subtitle_pipeline_var.set(options.get("subtitle_pipeline", options.get("title_pipeline", DEFAULT_SUBTITLE_PIPELINE)))
        self.subtitle_check_font_compatibility_var.set(
            options.get("subtitle_check_font_compatibility", DEFAULT_SUBTITLE_CHECK_FONT_COMPATIBILITY))
        self.update_subtitle_pipeline_ui()
        self.subtitle_bold_var.set(options.get("subtitle_bold", DEFAULT_SUBTITLE_BOLD))
        self.subtitle_italic_var.set(options.get("subtitle_italic", DEFAULT_SUBTITLE_ITALIC))
        self.subtitle_underline_var.set(options.get("subtitle_underline", DEFAULT_SUBTITLE_UNDERLINE))
        self.subtitle_margin_v_var.set(options.get("subtitle_margin_v", DEFAULT_SUBTITLE_MARGIN_V))
        self.subtitle_margin_l_var.set(options.get("subtitle_margin_l", DEFAULT_SUBTITLE_MARGIN_L))
        self.subtitle_margin_r_var.set(options.get("subtitle_margin_r", DEFAULT_SUBTITLE_MARGIN_R))
        self.subtitle_seam_h_offset_var.set(
            options.get("subtitle_seam_h_offset", DEFAULT_SUBTITLE_SEAM_H_OFFSET))
        self.subtitle_seam_v_offset_var.set(
            options.get("subtitle_seam_v_offset", DEFAULT_SUBTITLE_SEAM_V_OFFSET))
        self.fill_color_var.set(options.get("fill_color", DEFAULT_FILL_COLOR))
        self.fill_alpha_var.set(options.get("fill_alpha", DEFAULT_FILL_ALPHA))
        self.outline_color_var.set(options.get("outline_color", DEFAULT_OUTLINE_COLOR))
        self.outline_alpha_var.set(options.get("outline_alpha", DEFAULT_OUTLINE_ALPHA))
        self.outline_width_var.set(options.get("outline_width", DEFAULT_OUTLINE_WIDTH))
        self.shadow_color_var.set(options.get("shadow_color", DEFAULT_SHADOW_COLOR))
        self.shadow_alpha_var.set(options.get("shadow_alpha", DEFAULT_SHADOW_ALPHA))
        self.shadow_offset_x_var.set(options.get("shadow_offset_x", DEFAULT_SHADOW_OFFSET_X))
        self.shadow_offset_y_var.set(options.get("shadow_offset_y", DEFAULT_SHADOW_OFFSET_Y))
        self.shadow_blur_var.set(options.get("shadow_blur", DEFAULT_SHADOW_BLUR))
        self.shadow_blur_only_var.set(options.get("shadow_blur_only", DEFAULT_SHADOW_BLUR_ONLY))
        self.shadow_spread_var.set(options.get("shadow_spread", DEFAULT_SHADOW_SPREAD))
        self.shadow_blur_mode_var.set(options.get("shadow_blur_mode", DEFAULT_SHADOW_BLUR_MODE))
        _bs = str(options.get("subtitle_border_style", DEFAULT_SUBTITLE_BORDER_STYLE))
        self.subtitle_border_style_var.set("3 - Bounding Box" if _bs.startswith("3") else "1 - Drop Shadow")
        self.subtitle_bg_enabled_var.set(options.get("subtitle_bg_enabled", DEFAULT_SUBTITLE_BG_ENABLED))
        self.subtitle_bg_mode_var.set(options.get("subtitle_bg_mode", DEFAULT_SUBTITLE_BG_MODE))
        self.subtitle_bg_color_var.set(options.get("subtitle_bg_color", DEFAULT_SUBTITLE_BG_COLOR))
        self.subtitle_bg_alpha_var.set(options.get("subtitle_bg_alpha", DEFAULT_SUBTITLE_BG_ALPHA))
        self.subtitle_bg_radius_var.set(options.get("subtitle_bg_radius", DEFAULT_SUBTITLE_BG_RADIUS))
        self.subtitle_bg_pad_x_var.set(options.get("subtitle_bg_pad_x", DEFAULT_SUBTITLE_BG_PAD_X))
        self.subtitle_bg_pad_y_var.set(options.get("subtitle_bg_pad_y", DEFAULT_SUBTITLE_BG_PAD_Y))
        if hasattr(self, 'subtitle_bg_swatch'):
            self.subtitle_bg_swatch.config(bg=self.subtitle_bg_color_var.get())
        self.lut_file_var.set(options.get("lut_file", DEFAULT_LUT_PATH))
        self.reformat_subtitles_var.set(options.get("reformat_subtitles", DEFAULT_REFORMAT_SUBTITLES))
        self.wrap_limit_var.set(options.get("wrap_limit", DEFAULT_WRAP_LIMIT))
        self.subtitle_max_lines_var.set(options.get("subtitle_max_lines", DEFAULT_SUBTITLE_MAX_LINES))
        self.multiline_wrap_var.set(options.get("preserve_multiline_subs", DEFAULT_MULTILINE_WRAP))
        self.audio_mono_var.set(options.get("audio_mono", DEFAULT_AUDIO_MONO))
        self.audio_stereo_downmix_var.set(options.get("audio_stereo_downmix", DEFAULT_AUDIO_STEREO_DOWNMIX))
        self.audio_stereo_sofalizer_var.set(
            options.get("audio_stereo_sofalizer", DEFAULT_AUDIO_STEREO_SOFALIZER))
        self.audio_surround_51_var.set(options.get("audio_surround_51", DEFAULT_AUDIO_SURROUND_51))
        self.audio_passthrough_var.set(options.get("audio_passthrough", DEFAULT_AUDIO_PASSTHROUGH))
        self.use_sharpening_var.set(options.get("use_sharpening", DEFAULT_USE_SHARPENING))
        self.ffmpeg_denoise_vulkan_var.set(options.get("ffmpeg_denoise_vulkan", DEFAULT_FFMPEG_DENOISE_VULKAN))
        self.sharpening_algo_var.set(options.get("sharpening_algo", DEFAULT_SHARPENING_ALGO))
        self.sharpening_strength_var.set(options.get("sharpening_strength", DEFAULT_SHARPENING_STRENGTH))
        self.output_suffix_override_var.set(options.get("output_suffix_override", ""))
        self.nvenc_preset_var.set(options.get("nvenc_preset", DEFAULT_NVENC_PRESET))
        self.nvenc_tune_var.set(options.get("nvenc_tune", DEFAULT_NVENC_TUNE))
        self.nvenc_profile_sdr_var.set(options.get("nvenc_profile_sdr", DEFAULT_NVENC_PROFILE_SDR))
        self.nvenc_profile_hdr_var.set(options.get("nvenc_profile_hdr", DEFAULT_NVENC_PROFILE_HDR))
        self.nvenc_rc_lookahead_var.set(options.get("nvenc_rc_lookahead", DEFAULT_NVENC_RC_LOOKAHEAD))
        self.nvenc_multipass_var.set(options.get("nvenc_multipass", DEFAULT_NVENC_MULTIPASS))
        self.nvenc_spatial_aq_var.set(options.get("nvenc_spatial_aq", DEFAULT_NVENC_SPATIAL_AQ))
        self.nvenc_temporal_aq_var.set(options.get("nvenc_temporal_aq", DEFAULT_NVENC_TEMPORAL_AQ))
        self.nvenc_bframes_var.set(options.get("nvenc_bframes", DEFAULT_NVENC_BFRAMES))
        self.nvenc_b_ref_mode_var.set(options.get("nvenc_b_ref_mode", DEFAULT_NVENC_B_REF_MODE))
        self.nvenc_intermediate_all_i_var.set(
            options.get("nvenc_intermediate_all_i", DEFAULT_NVENC_INTERMEDIATE_ALL_I))
        self.nvencc_decode_mode_var.set(options.get("nvencc_decode_mode", DEFAULT_NVENCC_DECODE_MODE))
        self.nvencc_color_tag_mode_var.set(
            options.get("nvencc_color_tag_mode", DEFAULT_NVENCC_COLOR_TAG_MODE))
        self.nvencc_color_prim_var.set(options.get("nvencc_color_prim", DEFAULT_NVENCC_COLOR_PRIM))
        self.nvencc_color_transfer_var.set(
            options.get("nvencc_color_transfer", DEFAULT_NVENCC_COLOR_TRANSFER))
        self.nvencc_color_matrix_var.set(options.get("nvencc_color_matrix", DEFAULT_NVENCC_COLOR_MATRIX))
        self.nvencc_output_depth_var.set(options.get("nvencc_output_depth", DEFAULT_NVENCC_OUTPUT_DEPTH))
        self.nvencc_strict_no_color_tagging_var.set(
            options.get("nvencc_strict_no_color_tagging", DEFAULT_NVENCC_STRICT_NO_COLOR_TAGGING))
        self.nvencc_subburn_shaping_var.set(
            options.get("nvencc_subburn_shaping", DEFAULT_NVENCC_SUBBURN_SHAPING))
        self.nvencc_subburn_brightness_var.set(
            options.get("nvencc_subburn_brightness", DEFAULT_NVENCC_SUBBURN_BRIGHTNESS))
        self.nvencc_subburn_contrast_var.set(
            options.get("nvencc_subburn_contrast", DEFAULT_NVENCC_SUBBURN_CONTRAST))
        self.nvencc_subburn_transparency_var.set(
            options.get("nvencc_subburn_transparency", DEFAULT_NVENCC_SUBBURN_TRANSPARENCY))
        self.nvencc_subburn_ts_offset_var.set(
            options.get("nvencc_subburn_ts_offset", DEFAULT_NVENCC_SUBBURN_TS_OFFSET))
        self.ffmpeg_threads_var.set(options.get("ffmpeg_threads", DEFAULT_FFMPEG_THREADS))
        self.ffmpeg_priority_var.set(normalize_ffmpeg_priority(
            options.get("ffmpeg_priority", DEFAULT_FFMPEG_PRIORITY)))
        self.encoder_family_var.set(options.get("encoder_family", DEFAULT_ENCODER_FAMILY))
        self.cpu_x264_preset_var.set(options.get("cpu_x264_preset", DEFAULT_CPU_X264_PRESET))
        self.cpu_x265_preset_var.set(options.get("cpu_x265_preset", DEFAULT_CPU_X265_PRESET))
        self.cpu_svtav1_preset_var.set(options.get("cpu_svtav1_preset", DEFAULT_CPU_SVTAV1_PRESET))
        self.cpu_crf_var.set(options.get("cpu_crf", DEFAULT_CPU_CRF))
        self._toggle_encoder_family_ui()
        self.max_size_mb_var.set(options.get("max_size_mb", str(DEFAULT_MAX_SIZE_MB)))
        self.max_duration_var.set(options.get("max_duration", str(DEFAULT_MAX_DURATION)))
        self.add_blank_end_var.set(options.get("add_blank_end", DEFAULT_ADD_BLANK_END))
        self.blank_end_duration_var.set(options.get("blank_end_duration", str(DEFAULT_BLANK_END_DURATION)))
        self._toggle_blank_end_options()
        self._update_codec_options(show_message=False)
        self._apply_backend_constraints()
        self._update_upscale_algo_options()
        self._toggle_superres_options()
        self.title_burn_var.set(options.get("title_burn_enabled", DEFAULT_TITLE_BURN_ENABLED))
        self.title_json_suffix_var.set(options.get("title_json_suffix", DEFAULT_TITLE_JSON_SUFFIX))
        self.title_remove_hashtags_var.set(
            options.get("title_remove_hashtags", DEFAULT_TITLE_REMOVE_HASHTAGS))
        self.title_enable_emoji_var.set(options.get("title_enable_emoji", DEFAULT_TITLE_ENABLE_EMOJI))
        self.title_autodetect_var.set(options.get("title_autodetect", DEFAULT_TITLE_AUTODETECT))
        self.title_override_var.set(options.get("title_override_text", DEFAULT_TITLE_OVERRIDE_TEXT))
        self.title_fallback_var.set(options.get("title_fallback_text", DEFAULT_TITLE_FALLBACK_TEXT))
        self.title_start_time_var.set(options.get("title_start_time", DEFAULT_TITLE_START_TIME))
        self.title_end_time_var.set(options.get("title_end_time", DEFAULT_TITLE_END_TIME))
        self.title_font_var.set(options.get("title_font", DEFAULT_TITLE_FONT))
        self.title_language_font_overrides = copy.deepcopy(options.get("title_language_font_overrides", DEFAULT_TITLE_LANGUAGE_FONT_OVERRIDES))
        self.title_check_font_compatibility_var.set(
            options.get("title_check_font_compatibility", DEFAULT_TITLE_CHECK_FONT_COMPATIBILITY))
        self.title_font_size_var.set(options.get("title_font_size", DEFAULT_TITLE_FONT_SIZE))
        self.title_spacing_var.set(options.get("title_spacing", DEFAULT_TITLE_SPACING))
        self.title_line_spacing_var.set(options.get("title_line_spacing", DEFAULT_TITLE_LINE_SPACING))
        self.title_reformat_var.set(options.get("title_reformat", DEFAULT_TITLE_REFORMAT))
        self.title_wrap_limit_var.set(options.get("title_wrap_limit", DEFAULT_TITLE_WRAP_LIMIT))
        self.title_preserve_line_breaks_var.set(options.get("title_preserve_line_breaks", DEFAULT_TITLE_PRESERVE_LINE_BREAKS))
        self.title_max_lines_var.set(options.get("title_max_lines", DEFAULT_TITLE_MAX_LINES))
        self.title_bold_var.set(options.get("title_bold", DEFAULT_TITLE_BOLD))
        self.title_italic_var.set(options.get("title_italic", DEFAULT_TITLE_ITALIC))
        self.title_underline_var.set(options.get("title_underline", DEFAULT_TITLE_UNDERLINE))
        self.title_alignment_var.set(options.get("title_alignment", DEFAULT_TITLE_ALIGNMENT))
        self.title_margin_v_var.set(options.get("title_margin_v", DEFAULT_TITLE_MARGIN_V))
        self.title_margin_l_var.set(options.get("title_margin_l", DEFAULT_TITLE_MARGIN_L))
        self.title_margin_r_var.set(options.get("title_margin_r", DEFAULT_TITLE_MARGIN_R))
        self.title_seam_h_offset_var.set(
            options.get("title_seam_h_offset", DEFAULT_TITLE_SEAM_H_OFFSET))
        self.title_seam_v_offset_var.set(
            options.get("title_seam_v_offset", DEFAULT_TITLE_SEAM_V_OFFSET))
        self.title_fill_color_var.set(options.get("title_fill_color", DEFAULT_TITLE_FILL_COLOR))
        self.title_fill_alpha_var.set(options.get("title_fill_alpha", DEFAULT_TITLE_FILL_ALPHA))
        self.title_outline_color_var.set(options.get("title_outline_color", DEFAULT_TITLE_OUTLINE_COLOR))
        self.title_outline_alpha_var.set(options.get("title_outline_alpha", DEFAULT_TITLE_OUTLINE_ALPHA))
        self.title_outline_width_var.set(options.get("title_outline_width", DEFAULT_TITLE_OUTLINE_WIDTH))
        self.title_shadow_color_var.set(options.get("title_shadow_color", DEFAULT_TITLE_SHADOW_COLOR))
        self.title_shadow_alpha_var.set(options.get("title_shadow_alpha", DEFAULT_TITLE_SHADOW_ALPHA))
        self.title_shadow_offset_x_var.set(
            options.get("title_shadow_offset_x", DEFAULT_TITLE_SHADOW_OFFSET_X))
        self.title_shadow_offset_y_var.set(
            options.get("title_shadow_offset_y", DEFAULT_TITLE_SHADOW_OFFSET_Y))
        self.title_shadow_blur_var.set(options.get("title_shadow_blur", DEFAULT_TITLE_SHADOW_BLUR))
        self.title_shadow_blur_only_var.set(options.get("title_shadow_blur_only", DEFAULT_TITLE_SHADOW_BLUR_ONLY))
        self.title_shadow_spread_var.set(options.get("title_shadow_spread", DEFAULT_TITLE_SHADOW_SPREAD))
        self.title_shadow_blur_mode_var.set(options.get("title_shadow_blur_mode", DEFAULT_TITLE_SHADOW_BLUR_MODE))
        _tbs = str(options.get("title_border_style", DEFAULT_TITLE_BORDER_STYLE))
        self.title_border_style_var.set("3 - Bounding Box" if _tbs.startswith("3") else "1 - Drop Shadow")
        self.title_bg_enabled_var.set(options.get("title_bg_enabled", DEFAULT_TITLE_BG_ENABLED))
        self.title_bg_mode_var.set(options.get("title_bg_mode", DEFAULT_TITLE_BG_MODE))
        self.title_bg_color_var.set(options.get("title_bg_color", DEFAULT_TITLE_BG_COLOR))
        self.title_bg_alpha_var.set(options.get("title_bg_alpha", DEFAULT_TITLE_BG_ALPHA))
        self.title_bg_radius_var.set(options.get("title_bg_radius", DEFAULT_TITLE_BG_RADIUS))
        self.title_bg_pad_x_var.set(options.get("title_bg_pad_x", DEFAULT_TITLE_BG_PAD_X))
        self.title_bg_pad_y_var.set(options.get("title_bg_pad_y", DEFAULT_TITLE_BG_PAD_Y))
        self.fill_swatch.config(bg=self.fill_color_var.get())
        self.outline_swatch.config(bg=self.outline_color_var.get())
        self.shadow_swatch.config(bg=self.shadow_color_var.get())
        if hasattr(self, 'title_fill_swatch'):
            self.title_fill_swatch.config(bg=self.title_fill_color_var.get())
        if hasattr(self, 'title_outline_swatch'):
            self.title_outline_swatch.config(bg=self.title_outline_color_var.get())
        if hasattr(self, 'title_shadow_swatch'):
            self.title_shadow_swatch.config(bg=self.title_shadow_color_var.get())
        if hasattr(self, 'title_bg_swatch'):
            self.title_bg_swatch.config(bg=self.title_bg_color_var.get())
        self._toggle_bitrate_override()
        self.toggle_fruc_fps()
        self._toggle_orientation_options()
        self._toggle_upscale_options()
        # v8.59: sync the Multi-stage Upscaling box visibility with the
        # checkbox state that was just loaded from the job/preset.
        self._update_multi_stage_options()
        self._toggle_audio_norm_options()
        self._update_audio_options_ui()
        self._on_delivery_target_changed()
        self._update_color_preset_options()
        self._is_loading_job_to_gui = False

    def duplicate_selected_jobs(self):
        selected_indices = self.job_listbox.curselection()
        if not selected_indices:
            return
        offset = 0
        for index in selected_indices:
            actual_index = index + offset
            original_job = self.processing_jobs[actual_index]
            new_job = copy.deepcopy(original_job)
            new_job['job_id'] = f"{original_job['job_id']}_copy_{time.time()}"
            new_job['display_name'] = f"{original_job['display_name']} (Copy)"
            self.processing_jobs.insert(actual_index + 1, new_job)
            self.job_listbox.insert(actual_index + 1, new_job['display_name'])
            offset += 1

    def measure_loudnorm_first_pass(self, file_path, options, base_dir=None):
        if options.get("audio_passthrough") or not options.get("normalize_audio", False):
            return None
        if options.get("audio_delivery_target", DEFAULT_DELIVERY_TARGET) != "custom":
            # Auto targets use single-pass loudnorm only
            return None
        print(f"--- Loudnorm Pass 1/2: Analyzing '{os.path.basename(file_path)}' ---")
        af_parts = []
        if options.get("use_loudness_war", False):
            t = options.get("comp_threshold"); r = options.get("comp_ratio")
            a = options.get("comp_attack"); re_val = options.get("comp_release")
            m = options.get("comp_makeup"); l = options.get("limit_limit")
            af_parts.append(f"acompressor=threshold={t}dB:ratio={r}:attack={a}:release={re_val}:makeup={m}")
            af_parts.append(f"alimiter=limit={l}dB:level=false")
        if options.get("use_dynaudnorm", False):
            f = options.get("dyn_frame_len"); g = options.get("dyn_gauss_win")
            p = options.get("dyn_peak"); m = options.get("dyn_max_gain")
            af_parts.append(f"dynaudnorm=f={f}:g={g}:p={p}:m={m}")
        lt = options.get("loudness_target")
        lra = options.get("loudness_range", DEFAULT_LOUDNESS_RANGE)
        tp = options.get("true_peak")
        af_parts.append(f"loudnorm=I={lt}:LRA={lra}:tp={tp}:print_format=json")
        af_string = ",".join(af_parts)
        cmd = [FFMPEG_CMD, "-hide_banner"]
        seek_start = options.get("seek_start")
        if seek_start is not None:
            cmd.extend(["-ss", str(seek_start)])
        seek_duration = options.get("seek_duration")
        if seek_duration is not None:
            cmd.extend(["-t", str(seek_duration)])
        cmd.extend(["-i", file_path, "-vn", "-sn", "-dn", "-af", af_string, "-f", "null", "-"])
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
            output = (result.stdout or "") + (result.stderr or "")
            json_match = re.search(r'\{[^{}]*"input_i"[^{}]*\}', output)
            if not json_match:
                json_match = re.search(r'\{[\s\S]*?"target_offset"[\s\S]*?\}', output)
            if json_match:
                stats = json.loads(json_match.group(0))
                measured = {
                    "input_i": stats.get("input_i", "-24.0"),
                    "input_tp": stats.get("input_tp", "-2.0"),
                    "input_lra": stats.get("input_lra", "7.0"),
                    "input_thresh": stats.get("input_thresh", "-34.0"),
                    "target_offset": stats.get("target_offset", "0.0"),
                }
                print(f"[INFO] Loudnorm measured: I={measured['input_i']} LUFS, "
                      f"TP={measured['input_tp']} dBTP, LRA={measured['input_lra']}, "
                      f"Offset={measured['target_offset']}")
                return measured
            else:
                print("[WARN] Loudnorm first-pass: Could not parse measurement JSON. "
                      "Falling back to single-pass.")
                return None
        except subprocess.TimeoutExpired:
            print("[WARN] Loudnorm first-pass timed out (>10min). Falling back to single-pass.")
            return None
        except Exception as e:
            print(f"[WARN] Loudnorm first-pass failed: {e}. Falling back to single-pass.")
            return None

    # =========================================================================
    # === v8.24: Audio dispatcher + auto targets ===
    # === v8.25: _auto_loudness_chain takes a track_kind argument ===
    # =========================================================================
    def build_audio_segment(self, file_path, options, base_dir=None, loudnorm_stats=None):
        target = options.get("audio_delivery_target", DEFAULT_DELIVERY_TARGET)
        if target == "custom":
            return self._build_custom_audio_segment(file_path, options, base_dir, loudnorm_stats), []
        if target == "archival":
            return self._build_archival_audio(file_path, options), []
        streams = get_audio_stream_info(file_path)
        if not streams:
            print("[WARN] No audio streams found; disabling audio.")
            return ["-an"], []
        primary = max(streams, key=lambda s: int(s.get("channels", 0)))
        src_idx = int(primary.get("index", 0))
        src_channels = int(primary.get("channels", 0))
        print(f"[INFO] Audio target '{target}': source has {src_channels} channels.")
        is_surround = src_channels >= 6
        if target == "youtube_stereo":
            use_sofalizer = is_surround
            return self._build_stereo_track(file_path, options, src_idx, src_channels,
                                            base_dir, loudnorm_stats, use_sofalizer), []
        if target == "youtube_stereo_51":
            if is_surround:
                return self._build_stereo_plus_51(file_path, options, src_idx, src_channels,
                                                   base_dir, loudnorm_stats)
            print(f"[INFO] Source is {src_channels}ch — YT Stereo + 5.1 degrades to stereo only.")
            return self._build_stereo_track(file_path, options, src_idx, src_channels,
                                            base_dir, loudnorm_stats, use_sofalizer=False), []
        if target == "youtube_stereo_eclipsa":
            if is_surround:
                return self._build_stereo_plus_eclipsa(file_path, options, src_idx, src_channels,
                                                        base_dir, loudnorm_stats)
            print(f"[INFO] Source is {src_channels}ch — YT Stereo + Eclipsa degrades to stereo only.")
            return self._build_stereo_track(file_path, options, src_idx, src_channels,
                                            base_dir, loudnorm_stats, use_sofalizer=False), []
        print(f"[WARN] Unknown delivery target '{target}'; using custom.")
        return self._build_custom_audio_segment(file_path, options, base_dir, loudnorm_stats), []

    def _passthrough_audio_args(self, file_path):
        # v8.68 PCM PASSTHROUGH FIX
        # Raw PCM copied into the temp .mka audio prepass cannot be muxed
        # into MP4 by NVEncC/libavformat ("unsupported channel layout"),
        # which leaves the MP4 without a moov atom (unplayable). Keep the
        # passthrough lossless by re-encoding PCM streams to FLAC, and
        # stream-copy everything else.
        args = ["-map", "0:a?", "-c:a", "copy"]
        try:
            streams = get_audio_stream_info(file_path)
        except Exception:
            streams = []
        for out_idx, s in enumerate(streams):
            codec = (s.get("codec_name") or "").lower()
            if codec.startswith("pcm_"):
                print(f"[INFO] Passthrough: audio stream {out_idx} is {codec}; "
                      f"encoding to lossless FLAC for MP4 compatibility.")
                args.extend([f"-c:a:{out_idx}", "flac"])
        return args

    def _build_archival_audio(self, file_path, options):
        streams = get_audio_stream_info(file_path)
        for s in streams:
            codec = (s.get("codec_name") or "").lower()
            if codec and codec not in YT_COMPATIBLE_CODECS:
                print(f"[WARN] Archival passthrough: source audio codec '{codec}' is not "
                      f"YouTube-compatible. The output MP4 will retain this codec and may "
                      f"fail to upload or play on YouTube/some players. "
                      f"Consider a YouTube target if upload is the goal.")
        return self._passthrough_audio_args(file_path)

    # === v8.25: track_kind parameter ===
    def _auto_loudness_chain(self, options, track_kind, loudnorm_stats=None):
        """Build the loudness chain for a single output track family.
        track_kind: 'mono' | 'stereo' | 'surround_51' | 'eclipsa'
        Returns [] if the user has scoped this track family out."""
        if not options.get(f"loudness_apply_{track_kind}", True):
            return []
        chain = []
        if options.get("use_loudness_war", False):
            chain.append(
                f"acompressor=threshold={options.get('comp_threshold')}dB"
                f":ratio={options.get('comp_ratio')}"
                f":attack={options.get('comp_attack')}"
                f":release={options.get('comp_release')}"
                f":makeup={options.get('comp_makeup')}"
            )
            chain.append(f"alimiter=limit={options.get('limit_limit')}dB:level=false")
        if options.get("use_dynaudnorm", False):
            chain.append(
                f"dynaudnorm=f={options.get('dyn_frame_len')}"
                f":g={options.get('dyn_gauss_win')}"
                f":p={options.get('dyn_peak')}"
                f":m={options.get('dyn_max_gain')}"
            )
        if options.get("normalize_audio", False):
            lt = options.get("loudness_target")
            lra = options.get("loudness_range", DEFAULT_LOUDNESS_RANGE)
            tp = options.get("true_peak")
            if loudnorm_stats:
                chain.append(
                    f"loudnorm=I={lt}:LRA={lra}:tp={tp}:linear=true"
                    f":measured_I={loudnorm_stats['input_i']}"
                    f":measured_tp={loudnorm_stats['input_tp']}"
                    f":measured_LRA={loudnorm_stats['input_lra']}"
                    f":measured_thresh={loudnorm_stats['input_thresh']}"
                    f":offset={loudnorm_stats['target_offset']}"
                )
            else:
                chain.append(f"loudnorm=I={lt}:LRA={lra}:tp={tp}:linear=true")
        return chain

    def _build_sofalizer_filter_str(self, options, safe_sofa):
        speakers = (options.get("sofa_speakers", DEFAULT_SOFA_SPEAKERS).strip()
                    or DEFAULT_SOFA_SPEAKERS)
        sofa_gain = (str(options.get("sofa_gain", DEFAULT_SOFA_GAIN)).strip()
                     or DEFAULT_SOFA_GAIN)
        sofa_norm = 1 if options.get("sofa_normalize", DEFAULT_SOFA_NORMALIZE) else 0
        expr = f"sofalizer=sofa={safe_sofa}:gain={sofa_gain}:normalize={sofa_norm}:speakers='{speakers}'"
        if options.get("sofa_limiter", DEFAULT_SOFA_LIMITER):
            sofa_limit = (str(options.get("sofa_limiter_limit", DEFAULT_SOFA_LIMITER_LIMIT)).strip()
                          or DEFAULT_SOFA_LIMITER_LIMIT)
            expr += f",alimiter=limit={sofa_limit}dB:level=false:asc=true"
        return expr

    def _surround_tag_filter(self, src_idx, src_channels, out_label):
        if src_channels >= 8:
            layout = "5.1.2"
            mapping = "0|1|2|3|4|5|6|7"
        else:
            layout = "5.1(side)"
            mapping = "0|1|2|3|4|5"
        return (f"[0:{src_idx}]asetpts=PTS-STARTPTS,"
                f"channelmap={mapping}:{layout}[{out_label.strip('[]')}]")

    def _build_stereo_track(self, file_path, options, src_idx, src_channels,
                            base_dir, loudnorm_stats, use_sofalizer):
        fc_parts = []
        if src_channels == 1:
            fc_parts.append(
                f"[0:{src_idx}]asetpts=PTS-STARTPTS,"
                f"pan=stereo|c0=c0|c1=c0[a_proc]"
            )
        elif src_channels == 2:
            fc_parts.append(
                f"[0:{src_idx}]asetpts=PTS-STARTPTS,"
                f"aformat=channel_layouts=stereo[a_proc]"
            )
        else:
            if use_sofalizer:
                sofa_path = options.get("sofa_file", "").strip()
                if not sofa_path or not os.path.exists(sofa_path):
                    raise VideoProcessingError(
                        f"Sofalizer required for surround source, but SOFA file not found: {sofa_path}")
                safe_sofa = escape_ffmpeg_filter_path(sofa_path, base_dir=base_dir)
                sofa_expr = self._build_sofalizer_filter_str(options, safe_sofa)
                fc_parts.append(self._surround_tag_filter(src_idx, src_channels, "a_tagged"))
                fc_parts.append(f"[a_tagged]{sofa_expr}[a_proc]")
            else:
                fc_parts.append(
                    f"[0:{src_idx}]asetpts=PTS-STARTPTS,"
                    f"aformat=channel_layouts=stereo[a_proc]"
                )
        loudness_chain = self._auto_loudness_chain(options, "stereo", loudnorm_stats)
        if loudness_chain:
            fc_parts.append(f"[a_proc]{','.join(loudness_chain)}[a_ln]")
            proc_tag = "[a_ln]"
        else:
            proc_tag = "[a_proc]"
        fc_parts.append(f"{proc_tag}aresample={AUDIO_SAMPLE_RATE}[a_final]")
        return (
            ["-filter_complex", ";".join(fc_parts),
             "-map", "[a_final]",
             "-c:a", "aac", "-b:a", f"{STEREO_BITRATE_K}k",
             "-disposition:a:0", "default",
             "-metadata:s:a:0", "title=Stereo"]
        )

    def _build_stereo_plus_51(self, file_path, options, src_idx, src_channels,
                              base_dir, loudnorm_stats):
        sofa_path = options.get("sofa_file", "").strip()
        if not sofa_path or not os.path.exists(sofa_path):
            raise VideoProcessingError(
                f"Sofalizer required for 'YouTube: Stereo + 5.1', but SOFA file not found: {sofa_path}")
        safe_sofa = escape_ffmpeg_filter_path(sofa_path, base_dir=base_dir)
        sofa_expr = self._build_sofalizer_filter_str(options, safe_sofa)

        # === v8.25: separate chains per family ===
        stereo_chain = self._auto_loudness_chain(options, "stereo", loudnorm_stats)
        surround_chain = self._auto_loudness_chain(options, "surround_51", loudnorm_stats)
        ln_stereo = ("," + ",".join(stereo_chain)) if stereo_chain else ""
        ln_surround = ("," + ",".join(surround_chain)) if surround_chain else ""

        fc = []
        fc.append(f"[0:{src_idx}]asetpts=PTS-STARTPTS,asplit=2[a_sofa_src][a_51_src]")
        if src_channels >= 8:
            sofa_layout, sofa_map = "5.1.2", "0|1|2|3|4|5|6|7"
        else:
            sofa_layout, sofa_map = "5.1(side)", "0|1|2|3|4|5"
        fc.append(f"[a_sofa_src]channelmap={sofa_map}:{sofa_layout}[a_tagged]")
        fc.append(
            f"[a_tagged]{sofa_expr}"
            f"{ln_stereo},aresample={AUDIO_SAMPLE_RATE}[stereo_final]"
        )
        fc.append(
            f"[a_51_src]channelmap=0|1|2|3|4|5:5.1(side)"
            f"{ln_surround},aresample={AUDIO_SAMPLE_RATE}[surround_final]"
        )
        return (
            ["-filter_complex", ";".join(fc),
             "-map", "[stereo_final]",
             "-map", "[surround_final]",
             "-c:a:0", "aac", "-b:a:0", f"{STEREO_BITRATE_K}k",
             "-disposition:a:0", "default",
             "-metadata:s:a:0", "title=Stereo (Binaural)",
             "-c:a:1", "aac", "-b:a:1", f"{SURROUND_BITRATE_K}k",
             "-disposition:a:1", "0",
             "-metadata:s:a:1", "title=5.1 Surround"],
            []
        )

    # === v8.25: Eclipsa topology fix — apply chain ONCE to the full bed ===
    def _build_stereo_plus_eclipsa(self, file_path, options, src_idx, src_channels,
                                    base_dir, loudnorm_stats):
        """Sofalizer stereo (default) + 5 IAMF streams laid out as a 5.1.2 audio element
        with binaural headphone rendering.

        v8.25 FIX: the loudness chain is applied ONCE to the full 5.1.2 bed BEFORE
        splitting into IAMF streams. Applying the chain per-stream (as v8.24 did)
        destroyed the surround image because acompressor/loudnorm are dynamic."""
        sofa_path = options.get("sofa_file", "").strip()
        if not sofa_path or not os.path.exists(sofa_path):
            raise VideoProcessingError(
                f"Sofalizer required for 'YouTube: Stereo + Eclipsa', but SOFA file not found: {sofa_path}")
        safe_sofa = escape_ffmpeg_filter_path(sofa_path, base_dir=base_dir)
        sofa_expr = self._build_sofalizer_filter_str(options, safe_sofa)

        has_heights = (src_channels >= 8)

        # === v8.25: separate chains per family ===
        eclipsa_chain = self._auto_loudness_chain(options, "eclipsa", loudnorm_stats)
        stereo_chain = self._auto_loudness_chain(options, "stereo", loudnorm_stats)
        ln_eclipsa = ("," + ",".join(eclipsa_chain)) if eclipsa_chain else ""
        ln_stereo = ("," + ",".join(stereo_chain)) if stereo_chain else ""

        fc = []
        # Step 1: split source. One leg goes through the loudness chain (bed),
        # the other goes straight into sofalizer (which has its own chain).
        fc.append(f"[0:{src_idx}]asetpts=PTS-STARTPTS,asplit=2[src_bed_in][src_sofa_in]")

        # Step 2: bed → tag 5.1.2 (or 5.1 if no heights) → apply loudness chain
        # ONCE → asplit=5 into the IAMF streams.
        if has_heights:
            bed_layout, bed_map = "5.1.2", "0|1|2|3|4|5|6|7"
        else:
            bed_layout, bed_map = "5.1(side)", "0|1|2|3|4|5"
        fc.append(
            f"[src_bed_in]channelmap={bed_map}:{bed_layout}"
            f"{ln_eclipsa}[bed_processed]"
        )
        fc.append(
            f"[bed_processed]asplit=5[s_front][s_back][s_top][s_center][s_lfe]"
        )

        # Step 3: per-IAMF-stream channel extraction. NOTE: no loudness chain here.
        fc.append(f"[s_front]channelmap=0|1:stereo,aresample={AUDIO_SAMPLE_RATE}[a_front]")
        fc.append(f"[s_back]channelmap=4|5:stereo,aresample={AUDIO_SAMPLE_RATE}[a_back]")
        if has_heights:
            fc.append(f"[s_top]channelmap=6|7:stereo,aresample={AUDIO_SAMPLE_RATE}[a_top]")
        else:
            fc.append(f"[s_top]channelmap=0|1:stereo,aresample={AUDIO_SAMPLE_RATE}[a_top]")
        fc.append(f"[s_center]channelmap=2:mono,aresample={AUDIO_SAMPLE_RATE}[a_center]")
        fc.append(f"[s_lfe]channelmap=3:mono,aresample={AUDIO_SAMPLE_RATE}[a_lfe]")

        # Step 4: Sofalizer binaural stereo (own chain).
        if has_heights:
            sofa_layout, sofa_map = "5.1.2", "0|1|2|3|4|5|6|7"
        else:
            sofa_layout, sofa_map = "5.1(side)", "0|1|2|3|4|5"

        fc.append(f"[src_sofa_in]channelmap={sofa_map}:{sofa_layout}[a_tagged]")
        fc.append(
            f"[a_tagged]{sofa_expr}"
            f"{ln_stereo},aresample={AUDIO_SAMPLE_RATE}[a_stereo]"
        )

        # Output stream order after video (st=0):
        #   st=1 a_stereo (AAC)   st=2 a_front   st=3 a_back
        #   st=4 a_top            st=5 a_center  st=6 a_lfe
        audio_args = [
            "-filter_complex", ";".join(fc),
            "-map", "[a_stereo]",
            "-map", "[a_front]",
            "-map", "[a_back]",
            "-map", "[a_top]",
            "-map", "[a_center]",
            "-map", "[a_lfe]",
            "-c:a:0", "aac", "-b:a:0", f"{STEREO_BITRATE_K}k",
            "-disposition:a:0", "default",
            "-metadata:s:a:0", "title=Stereo (Binaural)",
            "-c:a:1", "libopus", "-b:a:1", f"{IAMF_STREAM_BITRATE_K}k",
            "-c:a:2", "libopus", "-b:a:2", f"{IAMF_STREAM_BITRATE_K}k",
            "-c:a:3", "libopus", "-b:a:3", f"{IAMF_STREAM_BITRATE_K}k",
            "-c:a:4", "libopus", "-b:a:4", f"{IAMF_STREAM_BITRATE_K}k",
            "-c:a:5", "libopus", "-b:a:5", f"{IAMF_STREAM_BITRATE_K}k",
        ]
        if has_heights:
            layers = "layer=ch_layout=stereo,layer=ch_layout=5.1(side),layer=ch_layout=5.1.2"
        else:
            layers = "layer=ch_layout=stereo,layer=ch_layout=5.1(side)"
        stream_groups = [
            "-stream_group",
            f"type=iamf_audio_element:id=1:st=2:st=3:st=4:st=5:st=6:"
            f"audio_element_type=channel,"
            f"demixing=parameter_id=998,"
            f"recon_gain=parameter_id=999,"
            f"{layers}",
            "-stream_group",
            f"type=iamf_mix_presentation:id=2:stg=0:"
            f"annotations=en-us=default,"
            f"submix=parameter_id=100:parameter_rate=48000:default_mix_gain=0.0|"
            f"element=stg=0:headphones_rendering_mode=binaural:"
            f"annotations=en-us=5.1.2:parameter_id=101:parameter_rate=48000:default_mix_gain=0.0|"
            f"layout=sound_system=stereo:integrated_loudness=0.0:digital_peak=0.0",
        ]
        return audio_args, stream_groups

    def _build_custom_audio_segment(self, file_path, options, base_dir=None, loudnorm_stats=None):
        if options.get("audio_passthrough"):
            return self._passthrough_audio_args(file_path)
        audio_streams = get_audio_stream_info(file_path)
        if not audio_streams:
            return ["-an"]
        stereo_streams = [s for s in audio_streams if int(s.get("channels", 0)) == 2]
        surround_streams = [s for s in audio_streams if int(s.get("channels", 0)) >= 6]
        src_for_mono = (stereo_streams[0] if stereo_streams else
                        (surround_streams[0] if surround_streams else audio_streams[0]))
        src_for_hq = (surround_streams[0] if surround_streams else
                      (stereo_streams[0] if stereo_streams else audio_streams[0]))
        tracks_config = []
        if options.get("audio_mono"):
            tracks_config.append({"type": "mono", "source_index": src_for_mono['index'],
                                  "source_channels": int(src_for_mono.get("channels", 0))})
        if options.get("audio_stereo_downmix"):
            tracks_config.append({"type": "stereo_downmix", "source_index": src_for_hq['index'],
                                  "source_channels": int(src_for_hq.get("channels", 0))})
        if options.get("audio_stereo_sofalizer"):
            if int(src_for_hq.get("channels", 0)) >= 6:
                tracks_config.append({"type": "stereo_sofalizer", "source_index": src_for_hq['index'],
                                      "source_channels": int(src_for_hq.get("channels", 0))})
            else:
                print(f"[WARN] Sofalizer skipped: Best source for {os.path.basename(file_path)} "
                      f"is not 5.1/Surround.")
        if options.get("audio_surround_51"):
            tracks_config.append({"type": "surround_51", "source_index": src_for_hq['index'],
                                  "source_channels": int(src_for_hq.get("channels", 0))})
        if not tracks_config:
            print("[WARN] No valid audio tracks selected. Disabling audio.")
            return ["-an"]
        source_counts = Counter(t['source_index'] for t in tracks_config)
        fc_parts, specific_pads = [], {}
        for src_idx, count in source_counts.items():
            if count > 1:
                out_pads = [f"[src{src_idx}_{i}]" for i in range(count)]
                fc_parts.append(f"[0:{src_idx}]asplit={count}{''.join(out_pads)}")
                specific_pads[src_idx] = out_pads
            else:
                specific_pads[src_idx] = [f"[0:{src_idx}]"]
        final_maps = []
        output_audio_index = 0
        for track in tracks_config:
            track_type = track['type']
            src_idx = track['source_index']
            input_tag = specific_pads[src_idx].pop(0)
            proc_tag = f"[{track_type}_proc]"
            # === v8.25: map track_type to scope key ===
            _scope_key = {
                "mono": "mono",
                "stereo_downmix": "stereo",
                "stereo_sofalizer": "stereo",
                "surround_51": "surround_51",
            }.get(track_type)
            _apply_loudness = (
                options.get(f"loudness_apply_{_scope_key}", True) if _scope_key else True
            )
            if track_type == "mono":
                fc_parts.append(f"{input_tag}asetpts=PTS-STARTPTS,aformat=channel_layouts=mono{proc_tag}")
            elif track_type == "stereo_downmix":
                fc_parts.append(f"{input_tag}asetpts=PTS-STARTPTS,aformat=channel_layouts=stereo{proc_tag}")
            elif track_type == "stereo_sofalizer":
                sofa_path = options.get("sofa_file", "").strip()
                if not sofa_path or not os.path.exists(sofa_path):
                    raise VideoProcessingError(f"Sofalizer enabled, but SOFA file not found: {sofa_path}")
                safe_sofa = escape_ffmpeg_filter_path(sofa_path, base_dir=base_dir)
                sofa_expr = self._build_sofalizer_filter_str(options, safe_sofa)
                if track['source_channels'] >= 8:
                    sofa_layout, sofa_map = "5.1.2", "0|1|2|3|4|5|6|7"
                else:
                    sofa_layout, sofa_map = "5.1(side)", "0|1|2|3|4|5"
                fc_parts.append(
                    f"{input_tag}asetpts=PTS-STARTPTS,"
                    f"channelmap={sofa_map}:{sofa_layout},{sofa_expr}{proc_tag}")
            elif track_type == "surround_51":
                if track['source_channels'] >= 6:
                    fc_parts.append(
                        f"{input_tag}asetpts=PTS-STARTPTS,"
                        f"channelmap=channel_layout=5.1(side){proc_tag}")
                else:
                    fc_parts.append(
                        f"{input_tag}asetpts=PTS-STARTPTS,aformat=channel_layouts=5.1{proc_tag}")
            # === v8.25: guard the three chain blocks with _apply_loudness ===
            if _apply_loudness and options.get("use_loudness_war", False):
                t = options.get("comp_threshold"); r = options.get("comp_ratio")
                a = options.get("comp_attack"); re_val = options.get("comp_release")
                m = options.get("comp_makeup"); l = options.get("limit_limit")
                lw_tag = f"[{track_type}_lw]"
                fc_parts.append(
                    f"{proc_tag}acompressor=threshold={t}dB:ratio={r}:attack={a}"
                    f":release={re_val}:makeup={m},alimiter=limit={l}dB:level=false{lw_tag}")
                proc_tag = lw_tag
            if _apply_loudness and options.get("use_dynaudnorm", False):
                f = options.get("dyn_frame_len"); g = options.get("dyn_gauss_win")
                p = options.get("dyn_peak"); m = options.get("dyn_max_gain")
                dyn_tag = f"[{track_type}_dyn]"
                fc_parts.append(f"{proc_tag}dynaudnorm=f={f}:g={g}:p={p}:m={m}{dyn_tag}")
                proc_tag = dyn_tag
            if _apply_loudness and options.get("normalize_audio", False):
                lt = options.get("loudness_target")
                lra = options.get("loudness_range", DEFAULT_LOUDNESS_RANGE)
                tp = options.get("true_peak")
                ln_tag = f"[{track_type}_ln]"
                if loudnorm_stats:
                    fc_parts.append(
                        f"{proc_tag}loudnorm=I={lt}:LRA={lra}:tp={tp}:linear=true"
                        f":measured_I={loudnorm_stats['input_i']}"
                        f":measured_tp={loudnorm_stats['input_tp']}"
                        f":measured_LRA={loudnorm_stats['input_lra']}"
                        f":measured_thresh={loudnorm_stats['input_thresh']}"
                        f":offset={loudnorm_stats['target_offset']}{ln_tag}")
                else:
                    fc_parts.append(f"{proc_tag}loudnorm=I={lt}:LRA={lra}:tp={tp}:linear=true{ln_tag}")
                proc_tag = ln_tag
            resample_tag = f"[{track_type}_final]"
            fc_parts.append(f"{proc_tag}aresample={AUDIO_SAMPLE_RATE}{resample_tag}")
            final_maps.extend(["-map", resample_tag])
            if track_type == "mono":
                final_maps.extend([f"-c:a:{output_audio_index}", "aac",
                                   f"-b:a:{output_audio_index}", f"{MONO_BITRATE_K}k"])
                title = "Mono"
            elif "stereo" in track_type:
                final_maps.extend([f"-c:a:{output_audio_index}", "aac",
                                   f"-b:a:{output_audio_index}", f"{STEREO_BITRATE_K}k"])
                title = "Stereo (Binaural)" if track_type == "stereo_sofalizer" else "Stereo"
            elif track_type == "surround_51":
                final_maps.extend([f"-c:a:{output_audio_index}", "aac",
                                   f"-b:a:{output_audio_index}", f"{SURROUND_BITRATE_K}k"])
                title = "5.1 Surround"
            else:
                title = track_type
            disposition = "default" if output_audio_index == 0 else "0"
            final_maps.extend([f"-disposition:a:{output_audio_index}", disposition,
                               f"-metadata:s:a:{output_audio_index}", f"title={title}"])
            output_audio_index += 1
        return ["-filter_complex", ";".join(fc_parts)] + final_maps

    def _get_dynamic_range_subfolder_name(self, options):
        """Return 'HDR' or 'SDR' based on the job's target output_format."""
        fmt = (options.get("output_format", DEFAULT_OUTPUT_FORMAT) or "sdr").strip().lower()
        return "HDR" if fmt in ("hdr", "dolby_vision", "dv", "hlg", "truehdr") else "SDR"

    def _get_language_subfolder_name(self, job):
        """Extract a clean language folder name from job display_tag (e.g. '(-en)' -> 'en'), or '' if none."""
        tag = (job.get("display_tag") or "").strip()
        if not tag or tag in ("[No Subtitles]", "(Default)"):
            return ""
        if tag.startswith("[Embedded:"):
            inner = tag[len("[Embedded:"):].rstrip("]").strip()
            lang = inner.split("-", 1)[0].strip()
            return re.sub(r'[\\/*?:"<>|]', "", lang).strip()
        cleaned = tag.strip("()[]").lstrip("-_.").strip()
        return re.sub(r'[\\/*?:"<>|]', "", cleaned).strip()

    def _build_output_sub_paths(self, options, job, orientation):
        """Build ordered list of relative output subfolder segments for a job."""
        sub_paths = []
        override = (options.get("subfolder_override") or "").strip()
        if override:
            safe_ov = re.sub(r'[\\/*?:"<>|]', "", override).strip()
            if safe_ov:
                sub_paths.append(safe_ov)
            return sub_paths
        mode = options.get("subfolder_mode")
        if not mode:
            if options.get("group_by_resolution"):
                mode = "resolution"
            elif options.get("output_to_subfolders"):
                mode = "format_layout"
            elif options.get("group_by_preset") and not options.get("group_by_video"):
                mode = "preset"
            elif options.get("group_by_video") and not options.get("group_by_preset"):
                mode = "video"
            else:
                mode = "none"
        if mode == "resolution":
            res_folder = self._get_resolution_subfolder_name(options, job, orientation)
            safe_res = re.sub(r'[\\/*?:"<>|]', "", res_folder).strip()
            if safe_res:
                sub_paths.append(safe_res)
        elif mode == "format_layout":
            folder_name = (f"{options.get('resolution', DEFAULT_RESOLUTION)}_"
                           f"{options.get('output_format', DEFAULT_OUTPUT_FORMAT).upper()}")
            if orientation in ["hybrid (stacked)", "hybrid-duo (dual source)"]:
                eff_layout = self._resolve_hybrid_layout(options)
                folder_name += ("_Hybrid_SideBySide" if eff_layout == "side_by_side"
                                else "_Hybrid_Stacked")
            elif orientation == "vertical":
                folder_name += f"_Vertical_{options.get('vertical_aspect').replace(':', 'x')}"
            elif orientation == "original":
                folder_name += "_Original"
            else:
                h_aspect = options.get('horizontal_aspect').replace(':', 'x')
                if h_aspect != "16x9":
                    folder_name += f"_Horizontal_{h_aspect}"
            sub_paths.append(folder_name)
        elif mode == "preset":
            preset_name = job.get('preset_name', "Default")
            safe_preset = re.sub(r'[\\/*?:"<>|]', "", preset_name).strip() or "Default_Preset"
            sub_paths.append(safe_preset)
        elif mode == "video":
            original_basename = os.path.splitext(os.path.basename(job['video_path']))[0]
            safe_video_name = re.sub(r'[\\/*?:"<>|]', "", original_basename).strip()
            sub_paths.append(safe_video_name)
        else:
            if (not options.get("group_by_video", DEFAULT_GROUP_BY_VIDEO)
                    and not options.get("group_by_preset", DEFAULT_GROUP_BY_PRESET)
                    and not options.get("group_by_dr", DEFAULT_GROUP_BY_DR)
                    and not options.get("group_by_language", DEFAULT_GROUP_BY_LANGUAGE)):
                sub_paths.append(DEFAULT_SINGLE_OUTPUT_DIR_NAME)
        if mode != "preset" and options.get("group_by_preset", DEFAULT_GROUP_BY_PRESET):
            preset_name = job.get('preset_name', "Default")
            safe_preset = re.sub(r'[\\/*?:"<>|]', "", preset_name).strip() or "Default_Preset"
            sub_paths.append(safe_preset)
        if mode != "video" and options.get("group_by_video", DEFAULT_GROUP_BY_VIDEO):
            original_basename = os.path.splitext(os.path.basename(job['video_path']))[0]
            safe_video_name = re.sub(r'[\\/*?:"<>|]', "", original_basename).strip()
            sub_paths.append(safe_video_name)
        if options.get("group_by_dr", DEFAULT_GROUP_BY_DR):
            sub_paths.append(self._get_dynamic_range_subfolder_name(options))
        if options.get("group_by_language", DEFAULT_GROUP_BY_LANGUAGE):
            lang_folder = self._get_language_subfolder_name(job)
            if lang_folder:
                sub_paths.append(lang_folder)
        if options.get("output_subfolder_by_subtitle", DEFAULT_SUBFOLDER_BY_SUBTITLE):
            tag = job.get('display_tag', "Subtitles")
            safe_subtitle_folder_name = re.sub(r'[\\/*?:"<>|]', "", tag).strip()
            if safe_subtitle_folder_name:
                sub_paths.append(safe_subtitle_folder_name)
        return sub_paths

    def _get_resolution_subfolder_name(self, options, job, orientation):
        res_key = options.get('resolution', DEFAULT_RESOLUTION)
        if str(res_key).lower() == "original":
            try:
                info = get_video_info(job['video_path'])
                target_w, target_h = self.compute_target_resolution_for_options(options, info, orientation)
                if target_w and target_h:
                    p_size = min(target_w, target_h)
                    return f"{p_size}p"
            except Exception as e:
                print(f"[WARN] Could not compute target resolution for "
                      f"'{job.get('display_name')}': {e}")
            return "original"
        return str(res_key)

    def _resolve_multi_stage_config(self, options, info, orientation, info_bot=None):
        """Resolve the multi-stage plan for one job.

        Returns a dict:
            needs_chain (bool)  -- run the two-hop pipeline
            inter_w/inter_h     -- intermediate (stage 1) target
            tgt_w/tgt_h         -- final target
            algo1/level1        -- stage 1 algorithm and its level
            algo2/level2        -- stage 2 (final NVEncC hop) algorithm/level

        v8.59: both hops can carry their own algorithm and level, held in
        `stage1_upscale_algo` / `stage1_upscale_level` and
        `stage2_upscale_algo` / `stage2_upscale_level`. Any value left on
        "source" inherits the main Upscale Algo / NVVFX SuperRes Mode /
        NGX VSR Quality controls, which is exactly the v8.28+ behavior.

        The chain is only entered when it can do something a single pass
        cannot: the requested upscale must exceed the AI upscalers' ~2x
        single-pass ceiling, the layout must not be hybrid-stacked (the
        prepass architecture cannot split it), and at least one hop must
        be an AI upscaler (two classical scale passes add nothing).
        """
        result = {
            "needs_chain": False,
            "inter_w": 0, "inter_h": 0,
            "tgt_w": 0, "tgt_h": 0,
            "algo1": resolve_stage_upscale_algo(options, "stage1_upscale_algo"),
            "algo2": resolve_stage_upscale_algo(options, "stage2_upscale_algo"),
        }
        result["level1"] = resolve_stage_upscale_level(
            options, "stage1_upscale_level", result["algo1"])
        result["level2"] = resolve_stage_upscale_level(
            options, "stage2_upscale_level", result["algo2"])
        # v8.59: NVVFX SuperRes strength per hop (None = omit the token).
        result["strength1"] = resolve_stage_upscale_strength(
            options, "stage1_upscale_strength", result["algo1"])
        result["strength2"] = resolve_stage_upscale_strength(
            options, "stage2_upscale_strength", result["algo2"])
        # Only an AI hop can be split into two useful passes; if neither
        # stage is an AI upscaler there is nothing to chain.
        if (result["algo1"] not in AI_UPSCALE_ALGOS
                and result["algo2"] not in AI_UPSCALE_ALGOS):
            return result
        # v8.35 SUPERRES FULL FIX: hybrid-stacked (single source split
        # into two independently-scaled blocks) cannot be prepassed by
        # the current architecture. Fall back to a single hop rather
        # than producing a half-superres composite.
        if orientation == "hybrid (stacked)":
            return result
        try:
            tgt_w, tgt_h = self.compute_target_resolution_for_options(
                options, info, orientation, info_bot=info_bot)
        except Exception:
            return result
        if not tgt_w or not tgt_h:
            return result
        result["tgt_w"], result["tgt_h"] = int(tgt_w), int(tgt_h)
        src_short = min(int(info.get("width", 0)), int(info.get("height", 0)))
        tgt_short = min(int(tgt_w), int(tgt_h))
        if src_short <= 0 or tgt_short <= 0:
            return result
        ratio = tgt_short / src_short
        if ratio <= 2.01:
            return result
        # v8.59 MULTI-STAGE SUPERRES TOGGLE
        # Checked (default) = chain the two-pass pipeline. Unchecked =
        # let the single AI pass attempt the whole ratio. The ratio check
        # above already ran so we can report exactly which jump is being
        # left to one pass.
        if not options.get("multi_stage_superres", DEFAULT_MULTI_STAGE_SUPERRES):
            print(f"[INFO] Multi-stage superres disabled by preset: "
                  f"single-pass {result['algo2']} "
                  f"{int(info.get('width', 0))}x{int(info.get('height', 0))} "
                  f"-> {tgt_w}x{tgt_h} ({ratio:.2f}x). Ratios "
                  f"beyond ~2x may fail or degrade.")
            return result
        # v8.57 SUPERRES INTERMEDIATE HEIGHT CAP
        # nvvfx-superres rejects any input taller than 2160 pixels.
        # The default half-target intermediate exceeds that for tall
        # aspect ratios: e.g. 7680x5760 (4:3 8K) has a half-target of
        # 3840x2880, which the final SR pass cannot consume.
        #
        # Cap the intermediate y-dim at 2160, preserving the target
        # aspect ratio, so the final SR pass gets a legal input. The
        # final pass then runs a larger single-stage upscale (2.67x
        # for the 4:3 8K case), which nvvfx-superres handles fine.
        _SR_MAX_INPUT_HEIGHT = 2160
        inter_w = max(2, ((tgt_w // 2) // 2) * 2)
        inter_h = max(2, ((tgt_h // 2) // 2) * 2)
        if inter_h > _SR_MAX_INPUT_HEIGHT:
            _scale = _SR_MAX_INPUT_HEIGHT / float(inter_h)
            inter_h = _SR_MAX_INPUT_HEIGHT
            inter_w = max(2, (int(round(inter_w * _scale)) // 2) * 2)
        result["needs_chain"] = True
        result["inter_w"], result["inter_h"] = inter_w, inter_h
        return result

    def _multi_stage_superres_info(self, options, info, orientation):
        """Return (needs_multi, intermediate_w, intermediate_h).

        Thin backward-compatible wrapper around
        `_resolve_multi_stage_config`, which is the single source of
        truth for the multi-stage decision and now carries the v8.59
        per-stage algorithm/level overrides as well.
        """
        cfg = self._resolve_multi_stage_config(options, info, orientation)
        if not cfg["needs_chain"]:
            return False, 0, 0
        return True, cfg["inter_w"], cfg["inter_h"]

    def _compute_hybrid_block_dims(self, options, info_top, info_bot,
                                     orientation, target_w, target_h):
        """Return position dimensions from the compositor's layout, before routing.

        Source metadata stays in Video 1/Video 2 order even when swapping.
        Using the shared layout also includes composite padding in AI targets.
        """
        layout = self._compute_hybrid_layout(
            options, info_top, info_bot, orientation, target_w, target_h)
        return layout["top_w"], layout["top_h"], layout["bot_w"], layout["bot_h"]

    def build_ffmpeg_command_and_run(self, job, orientation):
        global CURRENT_TEMP_FILE, CURRENT_JOB_TEMP_DIR
        options = copy.deepcopy(job['options'])
        encoder_backend = options.get("encoder_backend", DEFAULT_ENCODER_BACKEND)
        requested_orientation = orientation
        orientation = self._resolve_orientation(options, requested_orientation)
        if orientation in ["hybrid (stacked)", "hybrid-duo (dual source)"] and \
                encoder_backend in ["nvencc_only", "nvencc_video_with_ffmpeg_audio"]:
            print(f"[INFO] {orientation} requires FFmpeg preprocessing. "
                  f"Using 'nvencc_with_ffmpeg' for '{job['display_name']}'.")
            encoder_backend = "nvencc_with_ffmpeg"
            options["encoder_backend"] = encoder_backend
        if options.get("add_blank_end", DEFAULT_ADD_BLANK_END) and \
                encoder_backend in ["nvencc_only", "nvencc_video_with_ffmpeg_audio"]:
            print(f"[INFO] Appending blank video at end requires FFmpeg preprocessing. "
                  f"Using 'nvencc_with_ffmpeg' for '{job['display_name']}'.")
            encoder_backend = "nvencc_with_ffmpeg"
            options["encoder_backend"] = encoder_backend
        if options.get("fruc") and encoder_backend in ("nvencc_only", "nvencc_video_with_ffmpeg_audio"):
            encoder_backend = options["encoder_backend"] = "nvencc_with_ffmpeg"
            print("[INFO] Using FFmpeg preprocessing for frame interpolation.")
        if requested_orientation == "horizontal + vertical":
            merged_aspect = options.get("merged_aspect", DEFAULT_HORIZONTAL_ASPECT)
            if self._aspect_to_orientation(merged_aspect) == "vertical":
                options["vertical_aspect"] = merged_aspect
            else:
                options["horizontal_aspect"] = merged_aspect
        sub_paths = self._build_output_sub_paths(options, job, orientation)
        final_sub_path = os.path.join(*sub_paths) if sub_paths else DEFAULT_SINGLE_OUTPUT_DIR_NAME
        base_dir = os.path.dirname(job['video_path']) if self.output_mode == 'local' else os.getcwd()
        output_dir = os.path.join(base_dir, final_sub_path)
        os.makedirs(output_dir, exist_ok=True)
        CURRENT_JOB_TEMP_DIR = output_dir
        original_basename = os.path.splitext(os.path.basename(job['video_path']))[0]
        if orientation == "hybrid-duo (dual source)":
            explicit_top = options.get("hybrid_top_path", "").strip()
            if explicit_top and os.path.exists(explicit_top):
                original_basename = os.path.splitext(os.path.basename(explicit_top))[0]
            for sfx in ["-top", "_top", "-left", "_left"]:
                if original_basename.endswith(sfx):
                    original_basename = original_basename[:-len(sfx)]
                    break
        tag = job.get('display_tag', "").strip()
        safe_tag = re.sub(r'[\\/*?:"<>|]', "", tag).strip().replace(" ", "_")
        override = options.get("output_suffix_override", "").strip()
        suffix = override if override else job.get('preset_name', "")
        safe_suffix = re.sub(r'[\\/*?:"<>|]', "", suffix).strip().replace(" ", "_")
        name_parts = [original_basename]
        if safe_tag:
            name_parts.append(safe_tag)
        if safe_suffix:
            name_parts.append(safe_suffix)
        base_name_without_hash = "_".join(filter(None, name_parts))
        chapters = []
        if options.get("render_by_chapters"):
            try:
                chapters = get_video_chapters(job['video_path'])
            except Exception as e:
                print(f"[ERROR] Failed to extract chapters for {job['video_path']}: {e}")
        if not chapters:
            chapters = [{'index': 0, 'start_time': 0, 'end_time': None, 'title': None}]
        total_chapters = len(chapters) if options.get("render_by_chapters") else 1
        temp_extracted_srt = None
        do_subtitle_split = (options.get("render_by_chapters") and
                             options.get("split_subtitles_by_chapter") and
                             job.get('subtitle_path'))
        if do_subtitle_split:
            sub = job['subtitle_path']
            if sub.startswith("embedded:"):
                idx = sub.split(":")[1]
                temp_extracted_srt = extract_embedded_subtitle(job['video_path'], idx, output_dir)
            else:
                temp_extracted_srt = sub
        chapter_metadata = None
        if options.get("render_by_chapters"):
            need_ch_meta = (
                options.get("split_json_by_chapter")
                or bool((options.get("chapter_metadata_json_path") or "").strip())
                or (options.get("title_burn_enabled") and options.get("title_autodetect", DEFAULT_TITLE_AUTODETECT))
            )
            if need_ch_meta:
                top_sibling = (options.get("hybrid_top_path") or "").strip() if orientation == "hybrid-duo (dual source)" else ""
                ch_meta_path = find_chapter_metadata_json_file(
                    job['video_path'],
                    subtitle_path=job.get('subtitle_path'),
                    explicit_path=options.get("chapter_metadata_json_path", ""),
                    json_suffix=options.get("chapter_json_suffix", DEFAULT_CHAPTER_JSON_SUFFIX),
                    top_sibling_path=top_sibling,
                )
                if ch_meta_path:
                    chapter_metadata = load_chapter_metadata_json(ch_meta_path)
                    if chapter_metadata is not None:
                        print(f"[INFO] Loaded chapter metadata JSON: {os.path.basename(ch_meta_path)}")
        last_rendered_file = None
        chapter_iter = list(enumerate(chapters))
        if options.get("render_by_chapters") and options.get("_is_test_render"):
            if options.get("_test_all_chapters"):
                sel_indices = _parse_test_chapter_indices(options.get("_test_chapters_spec", ""), len(chapters))
            else:
                sel_indices = [0]
            chapter_iter = [(idx, chapters[idx]) for idx in sel_indices if 0 <= idx < len(chapters)]
            print(f"[TEST] Chapter split test mode: rendering {len(chapter_iter)}/{total_chapters} chapter(s) "
                  f"(chapters: {[idx + 1 for idx, _ in chapter_iter]})")
        for i, chapter in chapter_iter:
            ch_options = copy.deepcopy(options)
            if options.get("render_by_chapters"):
                ch_title = chapter.get('title') or f"Chapter_{i + 1}"
                safe_ch_title = re.sub(r'[\\/*?:"<>|]', "", ch_title).strip().replace(" ", "_")
                extra_hash_data = f"{job['video_path']}_{i}_{safe_ch_title}"
                ch_job_hash = get_job_hash(ch_options, extra_hash_data)
                base_chunk = _build_safe_output_base_chunk(
                    output_dir, base_name_without_hash, ch_job_hash, ch_options,
                    chapter_idx=i, safe_ch_title=safe_ch_title)
                out_ext = ".mkv" if _should_embed_hdr_lut(ch_options) else ".mp4"
                ch_output_file = os.path.join(output_dir, f"{base_chunk}{out_ext}")
                ch_srt_file = os.path.join(output_dir, f"{base_chunk}.srt")
                print(f"\n[INFO] Processing Chapter {i + 1}/{total_chapters}: {ch_title}")
                ch_options["seek_start"] = chapter['start_time']
                if chapter['end_time'] is not None:
                    ch_dur = chapter['end_time'] - chapter['start_time']
                    ch_options["seek_duration"] = min(5.0, ch_dur) if options.get("_is_test_render") else ch_dur
                elif options.get("_is_test_render"):
                    ch_options["seek_duration"] = 5.0
                if ch_options.get("audio_passthrough"):
                    ch_options["audio_passthrough"] = False
                    if not any([ch_options.get("audio_mono"),
                                ch_options.get("audio_stereo_downmix"),
                                ch_options.get("audio_stereo_sofalizer"),
                                ch_options.get("audio_surround_51")]):
                        ch_options["audio_stereo_downmix"] = True
                if do_subtitle_split and temp_extracted_srt and os.path.exists(temp_extracted_srt):
                    print(f"       -> Splitting subtitle chunk...")
                    success = split_srt_file(temp_extracted_srt, ch_srt_file,
                                             chapter['start_time'], chapter['end_time'])
                    if success:
                        print(f"       -> Exported {os.path.basename(ch_srt_file)}")
                        ch_options["segment_subtitle_path"] = ch_srt_file
                if chapter_metadata is not None:
                    ch_meta = resolve_chapter_metadata_entry(chapter_metadata, i, chapter)
                    if ch_meta:
                        ch_meta_title = (ch_meta.get("title") or "").strip()
                        if ch_meta_title:
                            ch_options["segment_title_override"] = ch_meta_title
                        if options.get("split_json_by_chapter"):
                            ch_json_file = os.path.join(output_dir, f"{base_chunk}.json")
                            try:
                                with open(ch_json_file, "w", encoding="utf-8") as jf:
                                    json.dump(ch_meta, jf, indent=2, ensure_ascii=False)
                                    jf.write("\n")
                                print(f"       -> Exported {os.path.basename(ch_json_file)}")
                            except Exception as e:
                                print(f"[WARN] Failed to export chapter metadata JSON {ch_json_file}: {e}")
            else:
                extra_hash_data = f"{job['video_path']}"
                ch_job_hash = get_job_hash(ch_options, extra_hash_data)
                base_chunk = _build_safe_output_base_chunk(
                    output_dir, base_name_without_hash, ch_job_hash, ch_options)
                out_ext = ".mkv" if _should_embed_hdr_lut(ch_options) else ".mp4"
                ch_output_file = os.path.join(output_dir, f"{base_chunk}{out_ext}")
                ch_srt_file = os.path.join(output_dir, f"{base_chunk}.srt")
            base_dir = os.path.dirname(job['video_path']) if self.output_mode == 'local' else os.getcwd()
            self._process_single_render_segment(job, ch_output_file, orientation, ch_options, output_dir,
                                                base_dir=base_dir)
            last_rendered_file = ch_output_file
        if do_subtitle_split and temp_extracted_srt and job['subtitle_path'].startswith("embedded:"):
            cleanup_single_temp_file(temp_extracted_srt)
        return last_rendered_file

    def _process_single_render_segment(self, job, output_file, orientation, options, output_dir, base_dir=None):
        global CURRENT_TEMP_FILE, CURRENT_JOB_TEMP_DIR
        ass_burn_path, temp_extracted_srt_path = None, None
        nvencc_subburn_path = None
        title_ass_path = None
        created_ass_files = []
        encoder_backend = options.get("encoder_backend", DEFAULT_ENCODER_BACKEND)
        base_dir = base_dir or os.getcwd()
        try:
            info = get_video_info(job['video_path'])
            self._resolve_dv_auto_match(options, info)

            hybrid_layout_info = None
            _seam_info_bot = None
            if orientation == "hybrid-duo (dual source)":
                _source1_path, _source2_path = self._resolve_hybrid_source_paths(
                    job['video_path'], options)
                _layout_info = get_video_info(_source1_path)
                _seam_info_bot = get_video_info(_source2_path)
                options["hybrid_bottom_path"] = _source2_path
                # Keep geometry tied to the original pair, never AI intermediates
                # or the swapped video routing. This tuple is render-local.
                hybrid_layout_info = (_layout_info, _seam_info_bot)
            else:
                _layout_info = info

            options["_cfr_rate"] = job_frame_rate(options, _layout_info)
            print(f"[INFO] Output frame timing: {options['_cfr_rate']} fps CFR")

            # v8.59 MULTI-STAGE PLAN
            # Both hops can carry their own algorithm/level via the
            # per-stage overrides. Whatever the combination, the chain
            # still needs the FFmpeg preprocessor backend so the
            # intermediate resolution can be targeted, and it always
            # records its plan in _multi_stage_plan for the prepass and
            # the final NVEncC pass to consume.
            _stage_cfg = self._resolve_multi_stage_config(
                options, _layout_info, orientation, info_bot=_seam_info_bot)
            options.pop("_multi_stage_plan", None)
            if _stage_cfg["needs_chain"]:
                if encoder_backend in ("nvencc_only",
                                       "nvencc_video_with_ffmpeg_audio"):
                    print(f"[INFO] Multi-stage upscaling requires FFmpeg "
                          f"preprocessing. Promoting backend to "
                          f"'nvencc_with_ffmpeg' for "
                          f"'{job['display_name']}'.")
                    encoder_backend = "nvencc_with_ffmpeg"
                    options["encoder_backend"] = encoder_backend
                options["_preproc_scale_override"] = (_stage_cfg["inter_w"],
                                                      _stage_cfg["inter_h"])
                options["_multi_stage_plan"] = _stage_cfg
                print(f"[INFO] Multi-stage: stage1={_stage_cfg['algo1']} "
                      f"-> {_stage_cfg['inter_w']}x{_stage_cfg['inter_h']}, "
                      f"stage2={_stage_cfg['algo2']} "
                      f"-> {_stage_cfg['tgt_w']}x{_stage_cfg['tgt_h']}.")
            else:
                options.pop("_preproc_scale_override", None)

            sub_target_w, sub_target_h = self.compute_target_resolution_for_options(
                options, _layout_info, orientation, info_bot=_seam_info_bot)
            if orientation in ["hybrid (stacked)", "hybrid-duo (dual source)"]:
                try:
                    _seam_layout = self._compute_hybrid_layout(
                        options, _layout_info, _seam_info_bot, orientation,
                        sub_target_w, sub_target_h, verbose=False)
                    sub_target_w = _seam_layout["canvas_w"]
                    sub_target_h = _seam_layout["canvas_h"]
                    if options.get("subtitle_alignment") == "seam" or options.get("title_alignment") == "seam":
                        options["calculated_pos"] = (
                            _seam_layout["seam_x"], _seam_layout["seam_y"])
                except Exception as _e:
                    print(f"[WARN] Failed to compute hybrid layout "
                          f"for '{job['display_name']}': {_e}")
            # v8.33 FROZEN TARGET FIX
            # Freeze the target resolution computed here, while
            # `info` still describes the SOURCE block.  The NVEncC
            # encode pass below runs on the preprocessor output --
            # a stacked canvas whose dimensions differ from the
            # source -- so recomputing the target there re-resolves
            # every "original" per-block aspect against the canvas
            # instead of the block, producing:
            #   hybrid-duo side-by-side -> 15360x2160 (over the
            #       NVEncC 8192 hardware limit)
            #   hybrid-duo stacked      -> 2160x6614 (should be
            #       2160x3914)
            # Freezing it here keeps both stages in agreement.
            options["_frozen_target_res"] = (sub_target_w, sub_target_h)
            segment_sub_path = options.get("segment_subtitle_path")
            nvencc_direct_backends = ("nvencc_only", "nvencc_video_with_ffmpeg_audio")
            if encoder_backend in nvencc_direct_backends and options.get("seek_start") is not None:
                subtitle_input = job.get('subtitle_path')
            else:
                subtitle_input = segment_sub_path or job.get('subtitle_path')
            if options.get("burn_subtitles") and subtitle_input:
                sub_identifier = subtitle_input
                subtitle_source_file = None
                if sub_identifier.startswith("embedded:"):
                    stream_index = int(sub_identifier.split(':')[1])
                    temp_extracted_srt_path = extract_embedded_subtitle(
                        job['video_path'], stream_index, temp_dir=output_dir)
                    if temp_extracted_srt_path:
                        subtitle_source_file = temp_extracted_srt_path
                    else:
                        print(f"[WARN] Could not extract embedded subtitle for "
                              f"'{job['display_name']}'.")
                elif os.path.exists(sub_identifier):
                    subtitle_source_file = sub_identifier
                if subtitle_source_file:
                    sub_ext = os.path.splitext(subtitle_source_file)[1].lower()
                    if sub_ext in [".ass", ".ssa"]:
                        ass_burn_path = create_temporary_ass_passthrough_file(subtitle_source_file)
                        if not ass_burn_path:
                            raise VideoProcessingError("Failed to prepare ASS subtitle file.")
                    else:
                        ass_burn_path = create_temporary_ass_file(subtitle_source_file, options,
                                                                  target_res=(sub_target_w, sub_target_h))
                        if not ass_burn_path:
                            raise VideoProcessingError("Failed to create styled ASS file.")
                    if ass_burn_path:
                        created_ass_files.append(ass_burn_path)
                    if options.get("subtitle_check_font_compatibility", DEFAULT_SUBTITLE_CHECK_FONT_COMPATIBILITY):
                        chk_font = options.get("subtitle_font", DEFAULT_SUBTITLE_FONT)
                        chk_res = check_subtitle_font_compatibility(subtitle_source_file, chk_font)
                        if chk_res:
                            sample_str = "', '".join(chk_res["samples"])
                            print(f"[WARN] Subtitle font compatibility notice for '{os.path.basename(subtitle_source_file)}': "
                                  f"{chk_res['total_missing']} character(s) (e.g. '{sample_str}') are missing from font '{chk_font}'.")
                            print(f"[WARN] In CPU mode, Windows DirectWrite font fallback searching may significantly slow down burn speed.")
            title_ass_path = None
            if options.get("title_burn_enabled"):
                # v8.65 priority: manual title -> JSON (if auto-detect on) ->
                # previously detected/legacy title -> preset fallback text.
                keep_emoji = options.get('title_enable_emoji', DEFAULT_TITLE_ENABLE_EMOJI)
                stored_title = (options.get("title_override_text", "") or "").strip()
                segment_title = (options.get("segment_title_override", "") or "").strip()
                title_text = ""
                if segment_title:
                    title_text = sanitize_title(
                        segment_title,
                        remove_hashtags=options.get('title_remove_hashtags', DEFAULT_TITLE_REMOVE_HASHTAGS),
                        keep_emoji=keep_emoji,
                    )
                elif stored_title and options.get("_title_source") == TITLE_SOURCE_MANUAL:
                    title_text = sanitize_title(stored_title, remove_hashtags=False,
                                                keep_emoji=keep_emoji)
                else:
                    if options.get("title_autodetect", DEFAULT_TITLE_AUTODETECT):
                        _, title_text = find_title_json_file(
                            job['video_path'], job.get('subtitle_path'),
                            options.get('title_json_suffix', ''),
                            remove_hashtags=options.get('title_remove_hashtags',
                                                        DEFAULT_TITLE_REMOVE_HASHTAGS),
                            keep_emoji=keep_emoji)
                    if not title_text and stored_title:
                        title_text = sanitize_title(stored_title, remove_hashtags=False,
                                                    keep_emoji=keep_emoji)
                    if not title_text:
                        fallback_title = (options.get("title_fallback_text", "") or "").strip()
                        if fallback_title:
                            title_text = sanitize_title(fallback_title, remove_hashtags=False,
                                                        keep_emoji=keep_emoji)
                if title_text:
                    if options.get("title_check_font_compatibility", DEFAULT_TITLE_CHECK_FONT_COMPATIBILITY):
                        chk_font = options.get("title_font", DEFAULT_TITLE_FONT)
                        title_overrides = options.get("title_language_font_overrides")
                        sub_path = job.get('subtitle_path') or options.get('segment_subtitle_path') or ''
                        if title_overrides and isinstance(title_overrides, dict) and sub_path:
                            base_name = os.path.basename(sub_path).lower()
                            for sfx, f_override in title_overrides.items():
                                if sfx and (sfx.lower() in base_name):
                                    chk_font = f_override
                                    break
                        chk_res = check_font_compatibility_for_text(title_text, chk_font)
                        if chk_res:
                            sample_str = "', '".join(chk_res["samples"])
                            print(f"[WARN] Title font compatibility notice: "
                                  f"{chk_res['total_missing']} character(s) (e.g. '{sample_str}') are missing from font '{chk_font}'.")
                            print(f"[WARN] In CPU mode, Windows DirectWrite font fallback searching may significantly slow down burn speed.")
                    title_ass_path = create_title_ass_file(title_text, options,
                                                           target_res=(sub_target_w, sub_target_h))
                    if title_ass_path:
                        created_ass_files.append(title_ass_path)
                        print(f"[INFO] Title burn: '{title_text[:50]}...'"
                              if len(title_text) > 50 else f"[INFO] Title burn: '{title_text}'")
                    else:
                        print("[WARN] Failed to create title ASS file.")
                else:
                    print("[WARN] Title burn enabled but no title text found.")
            duration = None
            raw_seek = options.get("seek_duration")
            if raw_seek is not None:
                try:
                    duration = float(raw_seek)
                except (TypeError, ValueError):
                    duration = None
            if duration is None:
                duration = get_file_duration(job['video_path'])
                try:
                    max_dur = float(options.get('max_duration', 0))
                except (TypeError, ValueError):
                    max_dur = 0.0
                if max_dur > 0:
                    duration = min(duration, max_dur)
            loudnorm_stats = None
            if options.get("normalize_audio", False) and not options.get("audio_passthrough"):
                loudnorm_stats = self.measure_loudnorm_first_pass(job['video_path'], options,
                                                                  base_dir=base_dir)
                if loudnorm_stats:
                    options["_loudnorm_stats"] = loudnorm_stats
            seek_start = options.get("seek_start")
            seek_duration = options.get("seek_duration")
            _src_trc = str(info.get("color_transfer", "")).lower()
            source_is_sdr = _src_trc not in ("smpte2084", "arib-std-b67")
            sdr_conv_requested = bool(options.get("sdr_to_hdr", False))
            do_sdr_conv = sdr_conv_requested and source_is_sdr
            _is_dv = (options.get("output_format") == "dolby_vision")
            _is_hdr = (options.get("output_format") == "hdr")
            _is_hybrid = orientation in ("hybrid (stacked)",
                                          "hybrid-duo (dual source)")
            options.pop("_dovi_rpu_path", None)
            options.pop("_inline_truehdr", None)
            options.pop("_hdr_to_sdr_lut_applied", None)
            dv_rpu_path = None
            dv_xml_path = None
            truehdr_intermediate = None
            effective_job = job
            effective_info = info
            _dv_basename = os.path.splitext(os.path.basename(job['video_path']))[0]

            # DV path: preprocessor MUST run first so cm_analyze sees PQ.
            if _is_dv and not _is_hybrid:
                if do_sdr_conv:
                    print("[INFO] SDR-HDR: running TrueHDR preprocessor for DV...")
                    sub_for_dv = create_merged_ass_for_nvencc(ass_burn_path, title_ass_path) if (options.get("burn_subtitles", True) and (ass_burn_path or title_ass_path)) else None
                    if sub_for_dv:
                        created_ass_files.append(sub_for_dv)
                    truehdr_intermediate = self._truehdr_preprocess(
                        job['video_path'], output_dir, options, info, subtitle_burn_path=sub_for_dv, base_dir=base_dir)
                    if sub_for_dv:
                        ass_burn_path = None
                        title_ass_path = None
                        options["_subtitles_already_burned"] = True
                    register_temp_file(truehdr_intermediate)
                    effective_info = get_video_info(truehdr_intermediate)
                    effective_job = dict(job)
                    effective_job['video_path'] = truehdr_intermediate
                    # _truehdr_preprocess already trimmed to [seek_start, seek_start + seek_duration]
                    options.pop("seek_start", None)
                    seek_start = None
                    options["_force_pq_tags"] = True
                    options["_truehdr_preprocessed"] = True
                    if (encoder_backend == "nvencc_with_ffmpeg" and not options.get("fruc")
                            and not options.get("add_blank_end")):
                        encoder_backend = "nvencc_only"
                    # Multi-stage superres: DV path demotes the backend,
                    # which would lose the promotion. Reapply if the
                    # user's preset asked for superres on a >2x ratio.
                    if options.get("_preproc_scale_override"):
                        print("[INFO] DV + multi-stage superres: "
                              "keeping nvencc_with_ffmpeg for pre-scale.")
                        encoder_backend = "nvencc_with_ffmpeg"
                        options["encoder_backend"] = encoder_backend
                fmt_ok, dv_ok = check_dolby_tools()
                if not fmt_ok or not dv_ok:
                    raise VideoProcessingError(
                        "Dolby Vision output requires both cm_analyze and "
                        "dovi_tool on PATH.")
                # DV metadata is indexed by frame. Analyze the rendered pictures
                # whenever conversion would change the source frame sequence.
                analyze_source = encoder_backend != "nvencc_with_ffmpeg" and not options.get("fruc")
                if analyze_source:
                    analyze_source = bool(effective_info["time_base"] and not cadence_error(
                        effective_job["video_path"], options["_cfr_rate"], effective_info["time_base"]))
                if not analyze_source and encoder_backend != "ffmpeg_only":
                    encoder_backend = options["encoder_backend"] = "nvencc_with_ffmpeg"
                if analyze_source and not (encoder_backend == "ffmpeg_only" and options.get("add_blank_end")):
                    print(f"[INFO] Analyzing {os.path.basename(effective_job['video_path'])} "
                          f"for Dolby Vision metadata...")
                    dv_rpu_path, dv_xml_path = self._generate_dolby_vision_rpu(
                        effective_job['video_path'], output_dir, options, effective_info,
                        basename_override=_dv_basename)
                    options["_dovi_rpu_path"] = dv_rpu_path
            # HDR (non-DV) path: Smart Auto-Switch.
            # When resolution changes (e.g. upscaling 1080p -> 4K), run TrueHDR
            # as a dedicated preprocessor pass at source resolution to keep
            # NGX TrueHDR GPU workload low (4x/16x faster).
            # When resolution is 1:1, run TrueHDR inline in a single pass to
            # eliminate temporary intermediate files and disk I/O.
            elif do_sdr_conv and _is_hdr and not _is_hybrid:
                src_w = int(info.get("width", 0))
                src_h = int(info.get("height", 0))
                frozen_tgt = options.get("_frozen_target_res")
                if frozen_tgt:
                    tgt_w, tgt_h = frozen_tgt
                else:
                    tgt_w, tgt_h = self.compute_target_resolution_for_options(options, info, orientation)

                has_res_change = (src_w > 0 and src_h > 0 and tgt_w > 0 and tgt_h > 0) and (src_w != tgt_w or src_h != tgt_h)
                has_multistage = bool(options.get("_preproc_scale_override"))

                pipe_mode = options.get("truehdr_pipeline", "auto")
                force_2pass = pipe_mode == "2-pass"
                force_1pass = pipe_mode == "1-pass"

                # Force 2-pass in auto mode if there is a subtitle burn to prevent dim subtitles
                has_subtitle = bool(options.get("burn_subtitles", False) and job.get("subtitle_path"))
                if pipe_mode == "auto" and has_subtitle:
                    force_2pass = True

                if force_2pass or (not force_1pass and (has_res_change or has_multistage)):
                    if force_2pass and pipe_mode == "auto" and has_subtitle:
                        reason = "forced (subtitle burn detected in auto mode)"
                    else:
                        reason = "forced" if force_2pass else f"({src_w}x{src_h} -> {tgt_w}x{tgt_h} scaling detected)"
                    print(f"[INFO] SDR-HDR: running TrueHDR preprocessor at source resolution {reason}...")
                    sub_for_th = create_merged_ass_for_nvencc(ass_burn_path, title_ass_path) if (options.get("burn_subtitles", True) and (ass_burn_path or title_ass_path)) else None
                    if sub_for_th:
                        created_ass_files.append(sub_for_th)
                    truehdr_intermediate = self._truehdr_preprocess(
                        job['video_path'], output_dir, options, info, subtitle_burn_path=sub_for_th, base_dir=base_dir)
                    if sub_for_th:
                        ass_burn_path = None
                        title_ass_path = None
                        options["_subtitles_already_burned"] = True
                    register_temp_file(truehdr_intermediate)
                    effective_info = get_video_info(truehdr_intermediate)
                    effective_job = dict(job)
                    effective_job['video_path'] = truehdr_intermediate
                    # _truehdr_preprocess already trimmed to [seek_start, seek_start + seek_duration]
                    options.pop("seek_start", None)
                    seek_start = None
                    options["_force_pq_tags"] = True
                    options["_truehdr_preprocessed"] = True
                else:
                    reason = "forced" if force_1pass else f"({src_w}x{src_h} matches target resolution)"
                    print(f"[INFO] SDR-HDR: running TrueHDR inline in 1 pass {reason}...")
                    options["_inline_truehdr"] = True
                    options["_force_pq_tags"] = True
            if encoder_backend == "nvencc_with_ffmpeg":
                # v8.59 MULTI-STAGE PREPASS DISPATCH
                # When stage 1 is an AI upscaler, run an NVEncC superres
                # prepass first and let the FFmpeg preprocessor follow at
                # the intermediate size (its scale step becomes a
                # near-no-op). When stage 1 is classical, the FFmpeg
                # preprocessor performs that hop itself from
                # _preproc_scale_override, so no prepass runs at all.
                _sr_override = options.get("_preproc_scale_override")
                _ms_plan = options.get("_multi_stage_plan") or {}
                _stage1_algo = _ms_plan.get(
                    "algo1", resolve_stage_upscale_algo(options, "stage1_upscale_algo"))
                _stage1_ai = _stage1_algo in AI_UPSCALE_ALGOS
                if _sr_override and _stage1_ai:
                    _sr_w, _sr_h = _sr_override
                    if orientation == "hybrid-duo (dual source)":
                        # v8.35 SUPERRES FULL FIX: both legs must be
                        # prepassed to their half-block dims. The
                        # single-leg path below would leave the bottom
                        # source at original resolution when the FFmpeg
                        # preprocessor stacks them.
                        _top_src, _bot_src = _source1_path, _source2_path
                        if not _bot_src or not os.path.exists(_bot_src):
                            raise VideoProcessingError(
                                "Multi-stage superres on hybrid-duo requires "
                                "both Video 1 and Video 2 sources.")
                        _top_info = get_video_info(_top_src)
                        _bot_info = get_video_info(_bot_src)
                        _bw_t, _bh_t, _bw_b, _bh_b = self._compute_hybrid_block_dims(
                            options, *hybrid_layout_info, orientation,
                            _sr_w, _sr_h)
                        if _hybrid_sources_swapped(options, orientation):
                            _bw_t, _bh_t, _bw_b, _bh_b = _bw_b, _bh_b, _bw_t, _bh_t
                        print("[INFO] Multi-stage superres (hybrid-duo): "
                              "prepass Video 1 {}x{} -> {}x{}, Video 2 {}x{} -> {}x{} ...".format(
                                  _top_info["width"], _top_info["height"],
                                  _bw_t, _bh_t,
                                  _bot_info["width"], _bot_info["height"],
                                  _bw_b, _bh_b))
                        _top_sr = self._nvvfx_superres_preprocess(
                            _top_src, output_dir, options, _bw_t, _bh_t,
                            algo=_stage1_algo,
                            level=_ms_plan.get("level1"),
                            strength=_ms_plan.get("strength1"))
                        _bot_sr = self._nvvfx_superres_preprocess(
                            _bot_src, output_dir, options, _bw_b, _bh_b,
                            algo=_stage1_algo,
                            level=_ms_plan.get("level1"),
                            strength=_ms_plan.get("strength1"))
                        register_temp_file(_top_sr)
                        register_temp_file(_bot_sr)
                        options["hybrid_top_path"] = _top_sr
                        options["hybrid_bottom_path"] = _bot_sr
                        options["_sr_prepass_sources"] = [_top_sr, _bot_sr]
                        if _should_apply_hdr_to_sdr_lut(options, _top_info, _bot_info):
                            options["_hdr_to_sdr_lut_applied"] = True
                    else:
                        _src_w = info["width"]
                        _src_h = info["height"]
                        print("[INFO] Multi-stage: stage 1 {} NVEncC "
                              "preprocessor {}x{} -> {}x{} ...".format(
                                  _stage1_algo, _src_w, _src_h, _sr_w, _sr_h))
                        _sr_intermediate = self._nvvfx_superres_preprocess(
                            effective_job["video_path"], output_dir, options,
                            _sr_w, _sr_h, algo=_stage1_algo,
                            level=_ms_plan.get("level1"),
                            strength=_ms_plan.get("strength1"))
                        register_temp_file(_sr_intermediate)
                        effective_job = dict(effective_job)
                        effective_job["video_path"] = _sr_intermediate
                        effective_info = get_video_info(_sr_intermediate)
                        options["_sr_prepass_source"] = _sr_intermediate
                        if _should_apply_hdr_to_sdr_lut(options, info):
                            options["_hdr_to_sdr_lut_applied"] = True
                elif _sr_override:
                    # v8.59 classical stage 1: no NVEncC prepass. The
                    # FFmpeg preprocessor scales the source straight to
                    # the intermediate target using the stage-1
                    # algorithm (see construct_ffmpeg_command), and the
                    # final NVEncC pass runs the stage-2 algorithm.
                    print("[INFO] Multi-stage: stage 1 {} is classical, so "
                          "the FFmpeg preprocessor scales to the "
                          "intermediate {}x{}; no NVEncC prepass.".format(
                              _stage1_algo, _sr_override[0], _sr_override[1]))
                # v8.35 NVENCC MKV + AUDIO-COPY FIX
                # The preprocessor writes Matroska, not MP4, because
                # NVEncC's reader cannot parse AAC 5.1 channel layouts
                # out of an MP4 container (FFmpeg puts them in the AAC
                # PCE, not an MP4 "chan" atom). Matroska declares them
                # in the container header, which NVEncC reads fine.
                # v8.44 PRO-RES COMPOSITE FOR DV
                # For hybrid+DV, output the preprocessor as ProRes so cm_analyze
                # reads the composite directly. Skips the HEVC->ProRes transcode
                # step entirely and lets NVEncC consume the same file.
                if _is_dv:
                    options["_dv_prores_preproc"] = True
                    _preproc_suffix = ".mov"
                else:
                    options.pop("_dv_prores_preproc", None)
                    _preproc_suffix = ".mkv"
                fd, temp_preproc = tempfile.mkstemp(suffix=_preproc_suffix,
                                                    prefix="vid_temp_preproc_",
                                                    dir=output_dir)
                os.close(fd)
                CURRENT_TEMP_FILE = temp_preproc
                register_temp_file(temp_preproc)
                _pipeline = options.get("subtitle_pipeline", DEFAULT_SUBTITLE_PIPELINE)
                has_subs = bool(ass_burn_path or title_ass_path)
                if _pipeline == "cpu_libass":
                    _defer_subs_to_nvencc = False
                    _defer_lut = False if has_subs else _can_defer_hdr_to_sdr_lut_to_nvencc(
                        options, effective_info, _seam_info_bot, orientation)
                else:
                    _defer_lut = _can_defer_hdr_to_sdr_lut_to_nvencc(
                        options, effective_info, _seam_info_bot, orientation)
                    _defer_subs_to_nvencc = (
                        not _is_dv
                        and not (do_sdr_conv and _is_hybrid)
                    )
                pre_ass = None if _defer_subs_to_nvencc else ass_burn_path
                pre_title_ass = None if _defer_subs_to_nvencc else title_ass_path
                pre_cmd = self.construct_ffmpeg_command(effective_job, temp_preproc, orientation,
                                                        pre_ass, options, pre_title_ass,
                                                        encoder_backend="preprocess", base_dir=base_dir,
                                                        hybrid_layout_info=hybrid_layout_info)
                if self.run_ffmpeg_command(pre_cmd, duration, options=options, cwd=base_dir) != 0:
                    raise VideoProcessingError(f"Error preprocessing {job['video_path']}")
                if not _defer_lut and _should_apply_hdr_to_sdr_lut(options, effective_info, _seam_info_bot):
                    options["_hdr_to_sdr_lut_applied"] = True
                composite_source = temp_preproc
                composite_info = get_video_info(temp_preproc)
                # Hybrid SDR→HDR: TrueHDR on composite
                if do_sdr_conv and _is_hybrid:
                    print("[INFO] SDR-HDR: running TrueHDR on composite...")
                    truehdr_intermediate = self._truehdr_preprocess(
                        temp_preproc, output_dir, options, composite_info)
                    register_temp_file(truehdr_intermediate)
                    composite_source = truehdr_intermediate
                    composite_info = get_video_info(truehdr_intermediate)
                    options["_force_pq_tags"] = True
                # Analyze the actual CFR frames after interpolation and compositing.
                if _is_dv:
                    fmt_ok, dv_ok = check_dolby_tools()
                    if not fmt_ok or not dv_ok:
                        raise VideoProcessingError(
                            "Dolby Vision output requires both cm_analyze and "
                            "dovi_tool on PATH.")
                    print("[INFO] Analyzing composite for Dolby Vision metadata...")
                    # v8.44: the composite is already trimmed to the chapter
                    # range by the FFmpeg preprocessor. Strip the original
                    # seek info so we do not over-trim the analysis source.
                    _dv_opts = copy.deepcopy(options)
                    _dv_opts.pop("seek_start", None)
                    _dv_opts.pop("seek_duration", None)
                    dv_rpu_path, dv_xml_path = self._generate_dolby_vision_rpu(
                        composite_source, output_dir, _dv_opts, composite_info,
                        basename_override=_dv_basename)
                    options["_dovi_rpu_path"] = dv_rpu_path
                nvencc_options = copy.deepcopy(options)
                nvencc_options.pop("seek_start", None)
                nvencc_options.pop("seek_duration", None)
                # v8.35 NVENCC MKV + AUDIO-COPY FIX
                # The FFmpeg preprocessor already built the final
                # audio tracks (delivery target, sofalizer, loudness
                # chain, both stereo + 5.1). NVEncC must not rebuild
                # them from legacy booleans or it drops tracks.
                nvencc_options["_audio_already_processed"] = True
                if _defer_subs_to_nvencc:
                    nvencc_subburn_path = create_merged_ass_for_nvencc(ass_burn_path, title_ass_path)
                    if nvencc_subburn_path:
                        created_ass_files.append(nvencc_subburn_path)
                nvencc_cmd = self.construct_nvencc_command(
                    composite_source, output_file, nvencc_options,
                    orientation, subtitle_burn_path=nvencc_subburn_path,
                    info=composite_info, base_dir=base_dir)
                if self.run_nvencc_command(nvencc_cmd, duration=duration,
                                           progress_callback=self.update_progress, cwd=base_dir) != 0:
                    raise VideoProcessingError(
                        f"Error encoding {job['video_path']} with NVEncC")
            elif encoder_backend == "nvencc_only":
                _pipeline = options.get("subtitle_pipeline", DEFAULT_SUBTITLE_PIPELINE)
                has_subs = bool(ass_burn_path or title_ass_path)
                if has_subs and _pipeline == "cpu_libass":
                    print("[INFO] Routing CPU libass subtitle burning via FFmpeg prepass for NVEncC...")
                    fd, temp_sub_preproc = tempfile.mkstemp(suffix=".mkv", prefix="vid_temp_libass_", dir=output_dir)
                    os.close(fd)
                    CURRENT_TEMP_FILE = temp_sub_preproc
                    register_temp_file(temp_sub_preproc)
                    sub_pre_cmd = self.construct_ffmpeg_command(
                        effective_job, temp_sub_preproc, orientation,
                        ass_burn_path, options, title_ass_path,
                        encoder_backend="preprocess", base_dir=base_dir
                    )
                    if self.run_ffmpeg_command(sub_pre_cmd, duration, options=options, cwd=base_dir) != 0:
                        raise VideoProcessingError(f"Error burning libass subtitles in prepass for {job['video_path']}")
                    sub_info = get_video_info(temp_sub_preproc)
                    nvencc_options = copy.deepcopy(options)
                    nvencc_options.pop("seek_start", None)
                    nvencc_options.pop("seek_duration", None)
                    nvencc_options["_audio_already_processed"] = True
                    nvencc_cmd = self.construct_nvencc_command(
                        temp_sub_preproc, output_file, nvencc_options,
                        orientation, subtitle_burn_path=None,
                        info=sub_info, base_dir=base_dir
                    )
                    if self.run_nvencc_command(nvencc_cmd, duration=duration,
                                               progress_callback=self.update_progress, cwd=base_dir) != 0:
                        raise VideoProcessingError(f"Error encoding {job['video_path']} with NVEncC")
                else:
                    nvencc_subburn_path = create_merged_ass_for_nvencc(ass_burn_path, title_ass_path)
                    if nvencc_subburn_path:
                        created_ass_files.append(nvencc_subburn_path)
                    nvencc_cmd = self.construct_nvencc_command(effective_job['video_path'], output_file, options,
                                                               orientation,
                                                               subtitle_burn_path=nvencc_subburn_path,
                                                               info=effective_info, base_dir=base_dir)
                    if self.run_nvencc_command(nvencc_cmd, duration=duration,
                                               progress_callback=self.update_progress, cwd=base_dir) != 0:
                        raise VideoProcessingError(
                            f"Error encoding {job['video_path']} with NVEncC")
            elif encoder_backend == "nvencc_video_with_ffmpeg_audio":
                fd, temp_audio = tempfile.mkstemp(suffix=".mka", prefix="vid_temp_audio_",
                                                  dir=output_dir)
                os.close(fd)
                CURRENT_TEMP_FILE = temp_audio
                register_temp_file(temp_audio)
                audio_cmd = self.construct_ffmpeg_audio_prepass(
                    effective_job['video_path'], temp_audio, options,
                    seek_start=seek_start, seek_duration=seek_duration,
                    base_dir=base_dir)
                if self.run_ffmpeg_command(audio_cmd, duration, options=options, cwd=base_dir) != 0:
                    raise VideoProcessingError(f"Error preprocessing audio for {job['video_path']}")
                nvencc_subburn_path = create_merged_ass_for_nvencc(ass_burn_path, title_ass_path)
                if nvencc_subburn_path:
                    created_ass_files.append(nvencc_subburn_path)
                nvencc_cmd = self.construct_nvencc_command(effective_job['video_path'], output_file, options,
                                                           orientation,
                                                           audio_source_path=temp_audio,
                                                           subtitle_burn_path=nvencc_subburn_path,
                                                           info=effective_info, base_dir=base_dir)
                if self.run_nvencc_command(nvencc_cmd, duration=duration,
                                           progress_callback=self.update_progress, cwd=base_dir) != 0:
                    raise VideoProcessingError(
                        f"Error encoding {job['video_path']} with NVEncC")
            else:
                cmd = self.construct_ffmpeg_command(effective_job, output_file, orientation, ass_burn_path,
                                                    options, title_ass_path, base_dir=base_dir)
                if self.run_ffmpeg_command(cmd, duration, options=options, cwd=base_dir) != 0:
                    raise VideoProcessingError(f"Error encoding {job['video_path']}")
            if options.get("output_format") == "dolby_vision":
                nvencc_native_dv = encoder_backend in (
                    "nvencc_with_ffmpeg", "nvencc_only",
                    "nvencc_video_with_ffmpeg_audio")
                if not nvencc_native_dv:
                    if dv_rpu_path is None:
                        analysis_options = dict(options, seek_start=None, seek_duration=None)
                        dv_rpu_path, dv_xml_path = self._generate_dolby_vision_rpu(
                            output_file, output_dir, analysis_options, get_video_info(output_file),
                            basename_override=_dv_basename)
                    print(f"[INFO] Injecting RPU into encoded file...")
                    dv_mp4 = self._inject_dolby_vision_rpu(
                        output_file, dv_rpu_path, output_dir)
                    try:
                        os.replace(dv_mp4, output_file)
                    except Exception as e:
                        raise VideoProcessingError(
                            f"Failed to replace output with DV file: {e}")
                else:
                    print("[INFO] NVEncC wrote DV metadata directly into the container.")
                if options.get("dovi_keep_xml", True) and dv_xml_path:
                    try:
                        final_xml = os.path.splitext(output_file)[0] + ".dolbyvision_metadata.xml"
                        shutil.copyfile(dv_xml_path, final_xml)
                    except Exception as e:
                        print(f"[WARN] Could not copy DV XML next to output: {e}")
                if dv_rpu_path and os.path.exists(dv_rpu_path):
                    try:
                        os.remove(dv_rpu_path)
                    except Exception:
                        pass
            if truehdr_intermediate and os.path.exists(truehdr_intermediate):
                try:
                    cleanup_single_temp_file(truehdr_intermediate)
                except Exception:
                    pass
            _sr_cleanup_list = list(options.get("_sr_prepass_sources", []))
            _single_sr = options.get("_sr_prepass_source")
            if _single_sr:
                _sr_cleanup_list.append(_single_sr)
            for _sr_path in _sr_cleanup_list:
                if _sr_path and os.path.exists(_sr_path):
                    try:
                        cleanup_single_temp_file(_sr_path)
                    except Exception:
                        pass

            if _should_embed_hdr_lut(options):
                output_file = self._attach_hdr_cube_lut(
                    output_file, options.get("hdr_lut_file", DEFAULT_HDR_LUT_PATH),
                    output_dir, base_dir=base_dir)

            print(f"File finalized => {output_file}")
            self.verify_output_file(output_file, options)
            if options.get("measure_loudness"):
                self.measure_loudness(output_file, options)
            return output_file
        finally:
            if CURRENT_TEMP_FILE:
                cleanup_single_temp_file(CURRENT_TEMP_FILE)
                CURRENT_TEMP_FILE = None
            if temp_extracted_srt_path:
                cleanup_single_temp_file(temp_extracted_srt_path)
            for af in set(created_ass_files):
                if af and os.path.exists(af):
                    cleanup_single_temp_file(af)
            CURRENT_JOB_TEMP_DIR = None

    def compute_target_bitrate_kbps(self, options, info, file_path):
        is_hdr_like = options.get("output_format") in ("hdr", "dolby_vision")
        bitrate_kbps = (int(options.get("manual_bitrate")) if options.get("override_bitrate")
                        else get_bitrate(options.get('resolution'), info["framerate"],
                                         is_hdr_like,
                                         source_height=info["height"], source_width=info["width"]))
        max_size_mb = float(options.get('max_size_mb', 0))
        max_duration = float(options.get('max_duration', 0))
        input_duration = get_file_duration(file_path)
        calc_duration = input_duration
        if max_duration > 0 and input_duration > max_duration:
            calc_duration = max_duration
        if max_size_mb > 0:
            total_bits = max_size_mb * 8 * 1024 * 1024
            audio_deduction_kbps = 0
            target_code = options.get("audio_delivery_target", DEFAULT_DELIVERY_TARGET)
            if target_code == "youtube_stereo":
                audio_deduction_kbps += STEREO_BITRATE_K
            elif target_code == "youtube_stereo_51":
                audio_deduction_kbps += STEREO_BITRATE_K + SURROUND_BITRATE_K
            elif target_code == "youtube_stereo_eclipsa":
                audio_deduction_kbps += STEREO_BITRATE_K + 5 * IAMF_STREAM_BITRATE_K
            elif target_code == "archival":
                audio_deduction_kbps += 384
            else:
                if options.get("audio_passthrough"):
                    audio_deduction_kbps += 384
                else:
                    if options.get("audio_mono"):
                        audio_deduction_kbps += MONO_BITRATE_K
                    if options.get("audio_stereo_downmix"):
                        audio_deduction_kbps += STEREO_BITRATE_K
                    if options.get("audio_stereo_sofalizer"):
                        audio_deduction_kbps += STEREO_BITRATE_K
                    if options.get("audio_surround_51"):
                        audio_deduction_kbps += SURROUND_BITRATE_K
            audio_bits = audio_deduction_kbps * 1000 * calc_duration
            available_video_bits = total_bits - audio_bits
            if available_video_bits > 0 and calc_duration > 0:
                max_video_rate_kbps = int((available_video_bits / calc_duration) / 1000)
                if max_video_rate_kbps < 100:
                    max_video_rate_kbps = 100
                if bitrate_kbps > max_video_rate_kbps:
                    print(f"[INFO] Constraint: Limiting video bitrate from {bitrate_kbps}k "
                          f"to {max_video_rate_kbps}k to fit {max_size_mb}MB limit.")
                    bitrate_kbps = max_video_rate_kbps
            else:
                print("[WARN] Max Size too small for audio/duration! Using minimal video bitrate (100k).")
                bitrate_kbps = 100
        return bitrate_kbps, max_duration, input_duration

    def _resolve_hybrid_source_paths(self, file_path, options):
        """Resolve stable Video 1/Video 2 inputs independently of screen positions."""
        explicit_top = options.get("hybrid_top_path", "").strip()
        if explicit_top and os.path.exists(explicit_top):
            file_path = explicit_top
        bot_path = self._resolve_hybrid_bot_path(file_path, options)
        if not bot_path:
            expected = self._derive_duo_bot_path(file_path)
            raise VideoProcessingError(
                f"Hybrid-Duo requires a Video 2 source. Could not find: {expected}")
        return file_path, bot_path

    def _resolve_hybrid_bot_path(self, file_path, options):
        bot_path = options.get("hybrid_bottom_path", "").strip()
        if bot_path and os.path.exists(bot_path):
            return bot_path
        if not file_path:
            return ""
        bot_path = self._derive_duo_bot_path(file_path)
        if os.path.exists(bot_path):
            return bot_path
        pairs, _, _ = self._get_duo_pair_rules()
        bot_path_alt = file_path
        for t, b in pairs:
            bot_path_alt = bot_path_alt.replace(t, b)
        if bot_path_alt != file_path and os.path.exists(bot_path_alt):
            return bot_path_alt
        return ""

    def _resolve_aspect_ratio(self, aspect_val, video_info, default_ratio="16:9"):
        # "adaptive" only has a meaning when there is a fixed canvas to
        # fill (see _compute_hybrid_layout). Everywhere else -- auto canvas,
        # superres prepass, target resolution math -- it falls back to the
        # source's native aspect ratio, same as "original".
        if str(aspect_val).lower() in ("original", "adaptive") and video_info:
            w = video_info.get("width", 16); h = video_info.get("height", 9)
            return w, h
        try:
            s = str(aspect_val).strip()
            if ":" in s:
                w_str, h_str = [p.strip() for p in s.split(":", 1)]
                ratio = Fraction(w_str) / Fraction(h_str)
            else:
                ratio = Fraction(s)
            if ratio > 0:
                return ratio.numerator, ratio.denominator
        except Exception:
            pass
        try:
            w_str, h_str = [p.strip() for p in str(default_ratio).split(":", 1)]
            ratio = Fraction(w_str) / Fraction(h_str)
            if ratio > 0:
                return ratio.numerator, ratio.denominator
        except Exception:
            pass
        return 16, 9

    def compute_target_resolution_for_options(self, options, info, orientation, info_bot=None):
        orientation = self._resolve_orientation(options, orientation)
        res_key = options.get('resolution')
        if orientation in ["hybrid (stacked)", "hybrid-duo (dual source)"]:
            aspect_str = options.get("merged_aspect", "9:16")
            eff_layout = self._resolve_hybrid_layout(options)
            info_b = info_bot if (orientation == "hybrid-duo (dual source)" and info_bot) else info
            if str(aspect_str).lower() == "auto":
                if eff_layout == "side_by_side":
                    height_map = {"144p": 144, "240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "2160p": 2160, "4320p": 4320,
                                  "HD": 1080, "4k": 2160, "8k": 4320}
                    if res_key and str(res_key).lower() == "original":
                        target_h = info.get("height", 1080) if info else 1080
                    else:
                        target_h = height_map.get(res_key, 1080)
                    try:
                        num_l, den_l = self._resolve_aspect_ratio(
                            options.get('hybrid_top_aspect', '16:9'), info, '16:9')
                        w_left = int(target_h * num_l / den_l)
                    except Exception:
                        w_left = int(target_h * 16 / 9)
                    try:
                        num_r, den_r = self._resolve_aspect_ratio(
                            options.get('hybrid_bottom_aspect', '16:9'), info_b, '16:9')
                        w_right = int(target_h * num_r / den_r)
                    except Exception:
                        w_right = int(target_h * 16 / 9)
                    return ((w_left + w_right) // 2) * 2, (target_h // 2) * 2
                else:
                    width_map = {"144p": 144, "240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "2160p": 2160, "4320p": 4320,
                                 "HD": 1080, "4k": 2160, "8k": 4320}
                    if res_key and str(res_key).lower() == "original":
                        target_w = info.get("width", 1080) if info else 1080
                    else:
                        target_w = width_map.get(res_key, 1080)
                    try:
                        num_t, den_t = self._resolve_aspect_ratio(
                            options.get('hybrid_top_aspect', '16:9'), info, '16:9')
                        h_top = int(target_w * den_t / num_t)
                    except Exception:
                        h_top = int(target_w * 9 / 16)
                    try:
                        num_b, den_b = self._resolve_aspect_ratio(
                            options.get('hybrid_bottom_aspect', '4:5'), info_b, '4:5')
                        h_bot = int(target_w * den_b / num_b)
                    except Exception:
                        h_bot = int(target_w * 5 / 4)
                    return (target_w // 2) * 2, ((h_top + h_bot) // 2) * 2
            canvas_orient = self._aspect_to_orientation(aspect_str, fallback="vertical")
            try:
                num, den = map(int, aspect_str.split(':'))
            except Exception:
                num, den = ((9, 16) if canvas_orient == "vertical" else (16, 9))
            # v8.48 -- canvas short side = source short side when
            # resolution is "original" and the canvas aspect is fixed.
            # Previously "original" fell through width_map.get(..., default)
            # and silently rendered at 1080p regardless of source size.
            _is_original_res = (str(res_key).lower() == "original")
            _src_w = int(info.get("width", 0)) if info else 0
            _src_h = int(info.get("height", 0)) if info else 0
            _src_short = min(_src_w, _src_h) if (_src_w > 0 and _src_h > 0) else 0
            if _is_original_res and _src_short > 0:
                if canvas_orient == "vertical":
                    target_w = (_src_short // 2) * 2
                    target_h = int(target_w * den / num)
                else:
                    target_h = (_src_short // 2) * 2
                    target_w = int(target_h * num / den)
                print(f"[INFO] Original-res hybrid canvas: source short side "
                      f"{_src_short} -> {target_w}x{target_h} "
                      f"(canvas {aspect_str})")
            else:
                if canvas_orient == "vertical":
                    # Portrait canvas: short side is the width. The
                    # current width_map is already short-side-anchored,
                    # so no change needed here.
                    width_map = {"144p": 144, "240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "2160p": 2160, "4320p": 4320,
                                 "HD": 1080, "4k": 2160, "8k": 4320}
                    target_w = width_map.get(res_key, 1080)
                    target_h = int(target_w * den / num)
                else:
                    # v8.58 SHORT-SIDE-ANCHORED RESOLUTION
                    # Landscape canvas: the short side is the height.
                    # Anchor on the requested "Xp" value as target_h
                    # and derive the width from the canvas aspect.
                    height_map = {"144p": 144, "240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "2160p": 2160, "4320p": 4320,
                                  "HD": 1080, "4k": 2160, "8k": 4320}
                    target_h = height_map.get(res_key, 1080)
                    target_w = int(target_h * num / den)
            return (target_w // 2) * 2, (target_h // 2) * 2
        if orientation == "vertical":
            width_map = {"144p": 144, "240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "2160p": 2160, "4320p": 4320,
                         "HD": 1080, "4k": 2160, "8k": 4320}
            if res_key and str(res_key).lower() == "original":
                _src_w = int(info.get("width", 0)) if info else 0
                _src_h = int(info.get("height", 0)) if info else 0
                _src_short = min(_src_w, _src_h) if (_src_w > 0 and _src_h > 0) else 1080
                target_w = (_src_short // 2) * 2
            else:
                target_w = width_map.get(res_key, 1080)
            try:
                num, den = map(int, options.get('vertical_aspect', '9:16').split(':'))
                target_h = int(target_w * den / num)
            except Exception:
                target_h = 1920
            return (target_w // 2) * 2, (target_h // 2) * 2
        if orientation == "original":
            target_w, target_h = compute_original_target_resolution(res_key, info)
            if not target_w or not target_h:
                return info["width"], info["height"]
            return target_w, target_h
        # v8.58 SHORT-SIDE-ANCHORED RESOLUTION
        # Horizontal output: the short side is the height, so anchor
        # on the requested "Xp" value as target_h and derive the width
        # from the configured aspect ratio. This keeps 4:3 and 5:4
        # outputs inside the same vertical envelope as 16:9.
        height_map = {"144p": 144, "240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080, "2160p": 2160, "4320p": 4320,
                      "HD": 1080, "4k": 2160, "8k": 4320}
        if res_key and str(res_key).lower() == "original":
            _src_w = int(info.get("width", 0)) if info else 0
            _src_h = int(info.get("height", 0)) if info else 0
            _src_short = min(_src_w, _src_h) if (_src_w > 0 and _src_h > 0) else 1080
            target_h = (_src_short // 2) * 2
        else:
            target_h = height_map.get(res_key, 1080)
        try:
            num, den = map(int, options.get('horizontal_aspect', '16:9').split(':'))
            target_w = int(target_h * num / den)
        except Exception:
            target_w = 1920
        return (target_w // 2) * 2, (target_h // 2) * 2

    @staticmethod
    def _chroma_to_pix_fmt(chroma, bit_depth):
        if chroma == "444":
            return "yuv444p10le"
        if chroma == "422":
            return "yuv422p10le"
        return "yuv420p10le" if bit_depth == 10 else "yuv420p"

    @staticmethod
    def _chroma_cpu_scale_flags(algo):
        return {"nearest": "neighbor", "bilinear": "bilinear",
                "bicubic": "bicubic", "lanczos": "lanczos"}.get(algo, "bicubic")

    @staticmethod
    def _chroma_h264_profile(chroma):
        return {"420": "high", "422": "high422", "444": "high444"}.get(chroma, "high")

    @staticmethod
    def _chroma_hevc_profile(chroma, is_hdr):
        if chroma == "444":
            return "main444-10"
        if chroma == "422":
            return "main422-10"
        return "main10" if is_hdr else "main"

    @staticmethod
    def build_nvencc_subburn_arg(safe_sub, options):
        opts = options or {}
        shaping = str(opts.get("nvencc_subburn_shaping", DEFAULT_NVENCC_SUBBURN_SHAPING)).strip().lower() or "complex"
        parts = [f"filename={safe_sub}", "charcode=utf-8", f"shaping={shaping}"]
        try:
            b = float(opts.get("nvencc_subburn_brightness", DEFAULT_NVENCC_SUBBURN_BRIGHTNESS))
            if abs(b) > 1e-4:
                parts.append(f"brightness={b:.2f}")
        except (ValueError, TypeError):
            pass
        try:
            c = float(opts.get("nvencc_subburn_contrast", DEFAULT_NVENCC_SUBBURN_CONTRAST))
            if abs(c - 1.0) > 1e-4:
                parts.append(f"contrast={c:.2f}")
        except (ValueError, TypeError):
            pass
        try:
            t = float(opts.get("nvencc_subburn_transparency", DEFAULT_NVENCC_SUBBURN_TRANSPARENCY))
            if t > 1e-4:
                parts.append(f"transparency={t:.2f}")
        except (ValueError, TypeError):
            pass
        try:
            ts = float(opts.get("nvencc_subburn_ts_offset", DEFAULT_NVENCC_SUBBURN_TS_OFFSET))
            if abs(ts) > 1e-4:
                parts.append(f"ts_offset={ts:.2f}")
        except (ValueError, TypeError):
            pass
        return ",".join(parts)

    def construct_nvencc_command(self, input_file, output_file, options, orientation,
                                 audio_source_path=None, subtitle_burn_path=None,
                                 info=None, base_dir=None):
        if info is None:
            info = get_video_info(input_file)
        _fmt = options.get("output_format", "")
        is_dv_output = (_fmt == "dolby_vision")
        is_hdr_output = _fmt in ("hdr", "dolby_vision")
        color_preset_key = (options.get("color_preset_hdr") if is_hdr_output else
                            options.get("color_preset_sdr", DEFAULT_COLOR_PRESET_SDR))
        color_info = COLOR_PRESET_LOOKUP.get(color_preset_key, COLOR_PRESET_LOOKUP["bt709"])
        bitrate_kbps, _, _ = self.compute_target_bitrate_kbps(options, info, input_file)
        # v8.33 FROZEN TARGET FIX
        # Prefer the target frozen at the FFmpeg-preprocessor stage.
        # Recomputing it here would resolve per-block "original"
        # aspect ratios against the stacked composite, which is
        # not what the user asked for.  `info` here is still the
        # composite and is still used for crop/pad math below.
        _frozen_target = options.get("_frozen_target_res")
        if _frozen_target:
            target_w, target_h = _frozen_target
        else:
            target_w, target_h = self.compute_target_resolution_for_options(
                options, info, orientation)
        aspect_mode = options.get("aspect_mode", "stretch")

        def _compute_center_crop(src_w, src_h, dst_w, dst_h):
            def _align_crop_dim(src_dim, crop_dim):
                crop_dim = max(2, min(src_dim, (crop_dim // 2) * 2))
                if (src_dim - crop_dim) % 4 != 0:
                    for candidate in (crop_dim - 2, crop_dim + 2):
                        if 2 <= candidate <= src_dim and (src_dim - candidate) % 4 == 0:
                            crop_dim = candidate
                            break
                return crop_dim
            try:
                src_ar = float(src_w) / float(src_h)
                dst_ar = float(dst_w) / float(dst_h)
            except Exception:
                return None
            if abs(src_ar - dst_ar) < 1e-6:
                return None
            if src_ar > dst_ar:
                crop_h = src_h
                crop_w = int(round(crop_h * dst_ar))
            else:
                crop_w = src_w
                crop_h = int(round(crop_w / dst_ar))
            crop_w = _align_crop_dim(src_w, crop_w)
            crop_h = _align_crop_dim(src_h, crop_h)
            left = max(0, (src_w - crop_w) // 2)
            right = max(0, src_w - crop_w - left)
            top = max(0, (src_h - crop_h) // 2)
            bottom = max(0, src_h - crop_h - top)
            if any(v % 2 != 0 for v in (left, top, right, bottom)):
                return None
            if left == 0 and right == 0 and top == 0 and bottom == 0:
                return None
            return left, top, right, bottom

        def _compute_pad(src_w, src_h, dst_w, dst_h, ox=0, oy=0):
            try:
                src_ar = float(src_w) / float(src_h)
                dst_ar = float(dst_w) / float(dst_h)
            except Exception:
                return None
            if abs(src_ar - dst_ar) < 1e-6:
                return None
            if src_ar > dst_ar:
                fit_w = dst_w
                fit_h = int(round(dst_w / src_ar))
                fit_h = (fit_h // 2) * 2
            else:
                fit_h = dst_h
                fit_w = int(round(dst_h * src_ar))
                fit_w = (fit_w // 2) * 2
            base_pl = (max(0, (dst_w - fit_w) // 2) // 2) * 2
            base_pt = (max(0, (dst_h - fit_h) // 2) // 2) * 2
            pad_left = (max(0, min(dst_w - fit_w, base_pl + ox)) // 2) * 2
            pad_right = (max(0, dst_w - fit_w - pad_left) // 2) * 2
            pad_top = (max(0, min(dst_h - fit_h, base_pt + oy)) // 2) * 2
            pad_bottom = (max(0, dst_h - fit_h - pad_top) // 2) * 2
            if pad_left == 0 and pad_right == 0 and pad_top == 0 and pad_bottom == 0:
                return None
            return pad_left, pad_top, pad_right, pad_bottom, fit_w, fit_h

        precrop = None
        use_precrop = (aspect_mode == "crop" and
                       (info["width"] != target_w or info["height"] != target_h))
        if use_precrop:
            precrop = _compute_center_crop(info["width"], info["height"], target_w, target_h)
        cuvid_codecs = {"h264", "hevc", "av1", "vp9", "mpeg1", "mpeg2", "vc1", "vp8", "mjpeg"}
        input_codec = str(info.get("codec_name", "")).lower()
        auto_use_avsw_reader = input_codec not in cuvid_codecs
        decode_mode = str(options.get("nvencc_decode_mode", DEFAULT_NVENCC_DECODE_MODE)).lower()
        if decode_mode == "avsw":
            use_avsw_reader = True
        elif decode_mode == "avhw":
            use_avsw_reader = False
        else:
            use_avsw_reader = auto_use_avsw_reader
        selected_codec = options.get("video_codec", DEFAULT_VIDEO_CODEC)
        codec_map = {"h264": "h264", "hevc": "hevc", "av1": "av1"}
        codec_name = codec_map.get(selected_codec, "h264")
        cmd = [NVENCC_CMD, "--avsw" if use_avsw_reader else "--avhw",
               "--codec", codec_name, "--output", output_file, "-i", input_file]
        cmd.extend(["--avsync", "forcecfr", "--fps", job_frame_rate(options, info)])
        # v8.40 EXACT-DURATION PIN (NVEncC muxer)
        # Same AAC-padding rationale as the FFmpeg path: without an
        # explicit output window, the container's mvhd reports the padded
        # audio length. --seek 0 --seekto N is NVEncC's equivalent of -t
        # and caps the output at N seconds regardless of codec padding.
        seek_start = options.get("seek_start")
        seek_duration = options.get("seek_duration")
        if seek_start is not None:
            cmd.extend(["--seek", str(seek_start)])
            if seek_duration is not None:
                seek_to = float(seek_start) + float(seek_duration)
                cmd.extend(["--seekto", f"{seek_to:.6f}"])
        else:
            _src_dur = get_file_duration(input_file)
            if _src_dur and _src_dur > 0:
                try:
                    _max_dur = float(options.get("max_duration", 0))
                except (TypeError, ValueError):
                    _max_dur = 0.0
                if _max_dur > 0 and _src_dur > _max_dur:
                    _src_dur = _max_dur
                cmd.extend(["--seek", "0", "--seekto", f"{_src_dur:.6f}"])
        cmd.extend(["--vbr", str(bitrate_kbps), "--max-bitrate", str(bitrate_kbps * 2)])
        nv_preset = options.get("nvenc_preset", DEFAULT_NVENC_PRESET)
        preset_map = {"p1": "performance", "p2": "performance", "p3": "performance",
                      "p4": "default", "p5": "quality", "p6": "quality", "p7": "quality"}
        cmd.extend(["--preset", preset_map.get(str(nv_preset).lower(), "default")])
        cmd.extend(["--lookahead", str(options.get("nvenc_rc_lookahead", DEFAULT_NVENC_RC_LOOKAHEAD))])
        cmd.extend(["--bframes", str(options.get("nvenc_bframes", DEFAULT_NVENC_BFRAMES))])
        multipass_map = {"disabled": "disabled", "qres": "2pass-quarter", "fullres": "2pass-full"}
        mp = multipass_map.get(options.get("nvenc_multipass", DEFAULT_NVENC_MULTIPASS))
        if mp:
            cmd.extend(["--multipass", mp])
        if options.get("nvenc_spatial_aq", DEFAULT_NVENC_SPATIAL_AQ) == "1":
            cmd.append("--aq")
        if options.get("nvenc_temporal_aq", DEFAULT_NVENC_TEMPORAL_AQ) == "1":
            cmd.append("--aq-temporal")
        bref = options.get("nvenc_b_ref_mode", DEFAULT_NVENC_B_REF_MODE)
        if bref in ["disabled", "each", "middle", "auto"]:
            cmd.extend(["--bref-mode", bref])
        color_tag_mode = str(options.get("nvencc_color_tag_mode", DEFAULT_NVENCC_COLOR_TAG_MODE)).lower()
        strict_no_color_tagging = bool(options.get(
            "nvencc_strict_no_color_tagging", DEFAULT_NVENCC_STRICT_NO_COLOR_TAGGING))
        if color_tag_mode == "custom":
            resolved_depth = str(options.get(
                "nvencc_output_depth", DEFAULT_NVENCC_OUTPUT_DEPTH)).strip().lower()
            if resolved_depth == "auto":
                resolved_depth = "10" if is_hdr_output else "8"
            if resolved_depth not in ["8", "10"]:
                resolved_depth = "10" if is_hdr_output else "8"
            color_prim = (str(options.get("nvencc_color_prim", DEFAULT_NVENCC_COLOR_PRIM)).strip()
                          or DEFAULT_NVENCC_COLOR_PRIM)
            color_transfer = (str(options.get("nvencc_color_transfer",
                                              DEFAULT_NVENCC_COLOR_TRANSFER)).strip()
                              or DEFAULT_NVENCC_COLOR_TRANSFER)
            color_matrix = (str(options.get("nvencc_color_matrix",
                                            DEFAULT_NVENCC_COLOR_MATRIX)).strip()
                            or DEFAULT_NVENCC_COLOR_MATRIX)
            auto_apply_color_tags = True
        else:
            resolved_depth = "10" if is_hdr_output else "8"
            color_prim = color_info["primaries"]
            color_transfer = color_info["trc"]
            color_matrix = color_info["matrix"]
            auto_apply_color_tags = True
        cmd.extend(["--output-depth", resolved_depth])
        if not strict_no_color_tagging and auto_apply_color_tags:
            cmd.extend(["--colorprim", color_prim, "--transfer", color_transfer,
                        "--colormatrix", color_matrix])
        if is_hdr_output and codec_name in ("hevc", "av1"):
            md = options.get("hdr_master_display", DEFAULT_HDR_MASTER_DISPLAY)
            cll = options.get("hdr_max_cll", DEFAULT_HDR_MAX_CLL)
            try:
                maxcll, maxfall = [x.strip() for x in cll.split(",")]
            except ValueError:
                maxcll, maxfall = "1000", "400"
            cmd.extend(["--master-display", md])
            cmd.extend(["--max-cll", f"{maxcll},{maxfall}"])
        if is_dv_output and codec_name == "hevc":
            rpu_path = str(options.get("_dovi_rpu_path", "")).strip()
            if rpu_path and os.path.exists(rpu_path):
                color_key = options.get("color_preset_hdr", "dolby_vision_pq")
                color_info = COLOR_PRESET_LOOKUP.get(
                    color_key, COLOR_PRESET_LOOKUP["dolby_vision_pq"])
                dv_profile = color_info.get("dv_profile", "8.1")
                cmd.extend(["--dolby-vision-profile", dv_profile])
                cmd.extend(["--dolby-vision-rpu", rpu_path])
        # v8.59 FINAL HOP ALGORITHM
        # The final NVEncC pass is stage 2 of a multi-stage job. It uses
        # stage2_upscale_algo / stage2_upscale_level when set, and falls
        # back to the main Upscale Algo + its level otherwise. A job
        # that is not chaining simply has no _multi_stage_plan and
        # behaves exactly as before.
        _ms_plan = options.get("_multi_stage_plan") or {}
        upscale_algo = _ms_plan.get(
            "algo2", resolve_stage_upscale_algo(options, "stage2_upscale_algo"))
        _stage2_level = _ms_plan.get(
            "level2",
            resolve_stage_upscale_level(options, "stage2_upscale_level", upscale_algo))
        # v8.59: stage-2 NVVFX SuperRes strength (None = omit the token).
        _stage2_strength = _ms_plan.get(
            "strength2",
            resolve_stage_upscale_strength(options, "stage2_upscale_strength",
                                           upscale_algo))

        # PATCH2_VID_PY - NVVFX SuperRes and NGX VSR only support ratio
        # >= 1.0. When a vertical crop makes the effective source frame
        # larger than the requested target (e.g. 3840x2160 -> --crop to
        # 1212x2160 -> requested 1080x1920 for the HD preset), NVEncC
        # aborts with:
        #     resize: nvvfx-superres not supported for resize ratio below 1.0.
        #     resize: Failed to init nvvfx filter: undeveloped feature..
        #     Unsupported vpp filter type.
        # Detect the downscale case against the effective source size
        # (after the centered precrop, when applicable) and fall back to
        # lanczos, which is already a supported value throughout the
        # pipeline. lanczos for that job. NVVFX is left in place for the
        # genuine-upscale cases (4K vertical crop etc.).
        _eff_src_w = int(info.get("width", 0))
        _eff_src_h = int(info.get("height", 0))
        if precrop:
            _eff_src_w = max(2, _eff_src_w - precrop[0] - precrop[2])
            _eff_src_h = max(2, _eff_src_h - precrop[1] - precrop[3])
        # v8.59: a chained job hands NVEncC a frame that is already at
        # the stage-1 intermediate geometry, so the original source dims
        # no longer describe the input. Compare against the geometry the
        # encode actually receives instead of the original source.
        if _ms_plan.get("needs_chain"):
            _eff_src_w = int(options.get("_preproc_scale_override", (0, 0))[0] or _eff_src_w)
            _eff_src_h = int(options.get("_preproc_scale_override", (0, 0))[1] or _eff_src_h)
        if (upscale_algo in ("nvvfx-superres", "ngx-vsr")
                and _eff_src_w > 0 and _eff_src_h > 0
                and (target_w < _eff_src_w or target_h < _eff_src_h)):
            print(f"[INFO] {upscale_algo} does not support downscaling "
                  f"({_eff_src_w}x{_eff_src_h} -> {target_w}x{target_h}); "
                  f"falling back to lanczos.")
            upscale_algo = "lanczos"
            _stage2_level = None
            _stage2_strength = None

        resize_algo = None
        if upscale_algo in ("nvvfx-superres", "ngx-vsr"):
            resize_algo = format_stage_resize_algo(upscale_algo, _stage2_level,
                                                   _stage2_strength)
            if (upscale_algo == "nvvfx-superres" and _stage2_strength is not None
                    and str(_stage2_level) == "1"):
                print(f"[WARN] superres-mode=1 (Performance-priority) with "
                      f"superres-strength={_stage2_strength}: strength is "
                      f"documented for Quality-priority mode (mode 0).")
        elif upscale_algo in CLASSICAL_UPSCALE_ALGOS:
            resize_algo = upscale_algo
        if _should_apply_hdr_to_sdr_lut(options, info):
            lut_path = os.path.abspath(options.get("lut_file", DEFAULT_LUT_PATH))
            print(f"[INFO] NVEncC HDR-to-SDR 3D LUT conversion: {os.path.basename(lut_path)}")
            cmd.extend(["--vpp-colorspace", f"matrix=bt2020nc:bt709,lut3d={lut_path},lut3d_interp=tetrahedral"])
        if precrop:
            cmd.extend(["--crop", f"{precrop[0]},{precrop[1]},{precrop[2]},{precrop[3]}"])
        if resize_algo and (info["width"] != target_w or info["height"] != target_h):
            output_res = f"{target_w}x{target_h}"
            pad_args = None
            if aspect_mode == "pad":
                _vo_units = str(options.get("video_offset_units",
                                             DEFAULT_VIDEO_OFFSET_UNITS)).lower()
                try:
                    _ox_f = float(options.get("video_offset_x", "0") or "0")
                except (TypeError, ValueError):
                    _ox_f = 0.0
                try:
                    _oy_f = float(options.get("video_offset_y", "0") or "0")
                except (TypeError, ValueError):
                    _oy_f = 0.0
                if _vo_units == "frac":
                    ox = int(round(_ox_f * target_w))
                    oy = int(round(_oy_f * target_h))
                else:
                    _res_scale = compute_resolution_scale_factor(target_w, target_h, options)
                    ox = int(round(_ox_f * _res_scale))
                    oy = int(round(_oy_f * _res_scale))
                pad_res = _compute_pad(info["width"], info["height"], target_w, target_h, ox, oy)
                if not pad_res:
                    output_res = f"{output_res},preserve_aspect_ratio=decrease"
                else:
                    pad_args = pad_res[:4]
            elif aspect_mode == "crop" and not precrop:
                output_res = f"{output_res},preserve_aspect_ratio=increase"
            cmd.extend(["--vpp-resize", f"{resize_algo}", "--output-res", output_res])
            if pad_args:
                pad_color_hex = options.get("pad_color", DEFAULT_PAD_COLOR).lstrip('#')
                cmd.extend(["--vpp-pad",
                            f"{pad_args[0]},{pad_args[1]},{pad_args[2]},{pad_args[3]},color={pad_color_hex}"])
        if options.get("nvenc_nvvfx_denoise"):
            strength = options.get("nvenc_nvvfx_denoise_strength", "0")
            cmd.extend(["--vpp-nvvfx-denoise", f"strength={strength}"])
        if options.get("nvenc_denoise_knn"):
            r = options.get("nvenc_denoise_knn_radius", "3")
            s = options.get("nvenc_denoise_knn_strength", "0.08")
            l = options.get("nvenc_denoise_knn_lerp", "0.20")
            th = options.get("nvenc_denoise_knn_th_lerp", "0.80")
            cmd.extend(["--vpp-knn", f"radius={r},strength={s},lerp={l},th_lerp={th}"])
        if options.get("nvenc_denoise_pmd"):
            c = options.get("nvenc_denoise_pmd_apply_count", "2")
            s = options.get("nvenc_denoise_pmd_strength", "100.00")
            t = options.get("nvenc_denoise_pmd_threshold", "100.00")
            cmd.extend(["--vpp-pmd", f"apply_count={c},strength={s},threshold={t}"])
        if options.get("nvenc_denoise_nlmeans"):
            s = options.get("nvenc_denoise_nlmeans_sigma", "0.005")
            h = options.get("nvenc_denoise_nlmeans_h", "0.05")
            cmd.extend(["--vpp-nlmeans", f"sigma={s},h={h}"])
        if options.get("nvenc_denoise_dct"):
            st = options.get("nvenc_denoise_dct_step", "2")
            s = options.get("nvenc_denoise_dct_sigma", "4.0")
            cmd.extend(["--vpp-denoise-dct", f"step={st},sigma={s}"])
        if options.get("nvenc_denoise_fft3d"):
            s = options.get("nvenc_denoise_fft3d_sigma", "1.00")
            a = options.get("nvenc_denoise_fft3d_amount", "1.00")
            cmd.extend(["--vpp-fft3d", f"sigma={s},amount={a}"])
        if options.get("nvenc_denoise_conv3d"):
            m = options.get("nvenc_denoise_conv3d_matrix", "standard")
            f = "fast=True" if options.get("nvenc_denoise_conv3d_fast") else "fast=False"
            cmd.extend(["--vpp-convolution3d", f"matrix={m},{f}"])
        if subtitle_burn_path and not options.get("_subtitles_already_burned", False):
            safe_sub = get_safe_filter_path(subtitle_burn_path, base_dir=base_dir)
            pipeline_mode = options.get("subtitle_pipeline", DEFAULT_SUBTITLE_PIPELINE) if options else DEFAULT_SUBTITLE_PIPELINE
            mode_lbl = "GPU (Direct CUDA)" if pipeline_mode == "gpu_cuda" else "CPU (libass Live)"
            print(f"[INFO] NVEncC Subtitle Burn Pipeline: {mode_lbl} [sub={os.path.basename(subtitle_burn_path)}]")
            cmd.extend(["--vpp-subburn", self.build_nvencc_subburn_arg(safe_sub, options)])
        if options.get("_inline_truehdr", False):
            th_c = options.get("truehdr_contrast", DEFAULT_TRUEHDR_CONTRAST)
            th_s = options.get("truehdr_saturation", DEFAULT_TRUEHDR_SATURATION)
            th_mg = options.get("truehdr_middlegray", DEFAULT_TRUEHDR_MIDDLEGRAY)
            cmd.extend(["--vpp-ngx-truehdr", f"contrast={th_c},saturation={th_s},middlegray={th_mg}"])
        if options.get("generate_log"):
            log_path = os.path.join(os.path.dirname(output_file),
                                    f"{os.path.splitext(os.path.basename(output_file))[0]}_nvencc.log")
            cmd.extend(["--log", log_path, "--log-level", "info"])
        if audio_source_path:
            cmd.extend(["--audio-source", audio_source_path])
        elif options and options.get("_audio_already_processed", False):
            # v8.35 NVENCC MKV + AUDIO-COPY FIX
            # The FFmpeg preprocessor already produced the final
            # audio tracks with the correct delivery-target layout,
            # loudness chain and channel mapping. Copy them straight
            # into the output container. Rebuilding from the legacy
            # audio_mono / audio_stereo_downmix / audio_surround_51
            # booleans would silently drop the 5.1 bed that the
            # user asked for via the delivery target.
            cmd.extend(["--audio-copy"])
        else:
            if options and options.get("audio_mono"):
                cmd.extend(["--audio-codec", "aac", "--audio-stream", ":mono",
                            "--audio-bitrate", str(MONO_BITRATE_K)])
            elif options and options.get("audio_stereo_downmix"):
                cmd.extend(["--audio-codec", "aac", "--audio-stream", ":stereo",
                            "--audio-bitrate", str(STEREO_BITRATE_K)])
            elif options and options.get("audio_surround_51"):
                cmd.extend(["--audio-codec", "aac", "--audio-stream", ":5.1",
                            "--audio-bitrate", str(SURROUND_BITRATE_K)])
            else:
                cmd.extend(["--audio-copy"])
        return cmd

    @contextmanager
    def _cfr_reader_command(self, cmd, work_dir):
        # NVEncC's avsw reader can pass VFR timestamps through even with
        # forcecfr. Feed it exact CFR frames when a timing conversion is needed.
        if "--avsw" not in cmd:
            yield cmd
            return
        input_index = cmd.index("-i") + 1
        source = cmd[input_index]
        rate = cmd[cmd.index("--fps") + 1]
        info = get_video_info(source)
        if info["time_base"] and not cadence_error(source, rate, info["time_base"]):
            yield cmd
            return
        fd, normalized = tempfile.mkstemp(prefix="vid_temp_cfr_", suffix=".nut", dir=work_dir)
        os.close(fd)
        register_temp_file(normalized)
        try:
            self.run_external_tool([
                FFMPEG_CMD, "-y", "-i", source, "-map", "0:v:0", "-map", "0:a?",
                "-vf", f"fps={rate}", "-c:v", "ffv1", "-c:a", "copy", normalized,
            ], "Normalize frame timestamps for NVEncC software decoding")
            prepared = list(cmd)
            prepared[input_index] = normalized
            yield prepared
        finally:
            cleanup_single_temp_file(normalized)

    def run_nvencc_command(self, cmd, duration=None, progress_callback=None, cwd=None):
        work_dir = os.path.dirname(os.path.abspath(cmd[cmd.index("--output") + 1]))
        with self._cfr_reader_command(cmd, work_dir) as prepared:
            return self._run_nvencc_process(prepared, duration, progress_callback, cwd)

    def _run_nvencc_process(self, cmd, duration, progress_callback, cwd):
        print("Running NVEncC command:")
        print(" ".join(f'"{c}"' if " " in c else c for c in cmd))
        global CURRENT_FFMPEG_PROCESS
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, env=env, text=True,
                                   encoding='utf-8', errors='replace', bufsize=1, cwd=cwd)
        CURRENT_FFMPEG_PROCESS = process
        carry = ""
        progress_line_active = False
        last_progress_len = 0
        if process.stdout:
            while True:
                ch = process.stdout.read(1)
                if ch == "":
                    if process.poll() is not None:
                        if carry.strip():
                            line = carry.strip()
                            sys.stdout.write(("\n" if progress_line_active else "") + line + "\n")
                            sys.stdout.flush()
                        break
                    continue
                if ch in ("\r", "\n"):
                    line = carry.strip()
                    carry = ""
                    if not line:
                        continue
                    if progress_callback:
                        match = re.search(r'\[\s*(\d+\.?\d*)%\]', line)
                        if match:
                            try:
                                progress_callback(float(match.group(1)))
                            except Exception:
                                pass
                    is_progress = any(tok in line for tok in ("fps", "frames", "%", "remaining"))
                    if is_progress:
                        pad = " " * max(0, last_progress_len - len(line))
                        sys.stdout.write("\r" + line + pad)
                        sys.stdout.flush()
                        progress_line_active = True
                        last_progress_len = len(line)
                    else:
                        if progress_line_active:
                            sys.stdout.write("\n")
                            progress_line_active = False
                            last_progress_len = 0
                        sys.stdout.write(line + "\n")
                        sys.stdout.flush()
                else:
                    carry += ch
            process.stdout.close()
        ret_code = process.wait()
        CURRENT_FFMPEG_PROCESS = None
        if progress_line_active:
            sys.stdout.write("\n")
        return ret_code

    def run_external_tool(self, cmd, label="external tool"):
        """Run an external tool, streaming its output to the console live.

        v8.52 STREAMING FIX
        Previously this used subprocess.run(capture_output=True), which
        buffered every line of the child's output until the process
        exited. Long-running children (NVEncC SuperRes prepass on
        ProRes masters, cm_analyze on 4K material, TrueHDR prepass on
        chapter-split sources, dovi_tool on large RPUs) therefore made
        the console appear frozen for minutes to hours. We now stream
        character-by-character, mirroring run_nvencc_command() and
        safe_ffmpeg_execution().
        """
        print(f"--- {label} ---")
        print(" ".join(f'"{c}"' if " " in c else c for c in cmd))
        global CURRENT_FFMPEG_PROCESS
        process = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, env=env, text=True,
            encoding="utf-8", errors="replace", bufsize=1)
        CURRENT_FFMPEG_PROCESS = process
        recent = deque(maxlen=200)
        carry = ""
        progress_line_active = False
        last_progress_len = 0
        return_code = 1
        try:
            while True:
                ch = process.stdout.read(1)
                if ch == "":
                    if process.poll() is not None:
                        if carry.strip():
                            line = carry.strip()
                            recent.append(line)
                            if progress_line_active:
                                sys.stdout.write("\n")
                            sys.stdout.write(line + "\n")
                            sys.stdout.flush()
                        break
                    continue
                if ch in ("\r", "\n"):
                    line = carry.strip()
                    carry = ""
                    if not line:
                        continue
                    recent.append(line)
                    is_progress = any(tok in line for tok in
                                      ("fps", "frames", "%", "remaining",
                                       "time=", "ETA", "Analyzing"))
                    if is_progress:
                        pad = " " * max(0, last_progress_len - len(line))
                        sys.stdout.write("\r" + line + pad)
                        sys.stdout.flush()
                        progress_line_active = True
                        last_progress_len = len(line)
                    else:
                        if progress_line_active:
                            sys.stdout.write("\n")
                            progress_line_active = False
                            last_progress_len = 0
                        sys.stdout.write(line + "\n")
                        sys.stdout.flush()
                else:
                    carry += ch
            process.stdout.close()
            return_code = process.wait()
            CURRENT_FFMPEG_PROCESS = None
        finally:
            if progress_line_active:
                sys.stdout.write("\n")
                sys.stdout.flush()
        if return_code != 0:
            tail = "\n".join(recent)
            raise VideoProcessingError(
                f"{label} failed (exit {return_code})\n"
                f"--- last output ---\n{tail}")
        return return_code

    def _resolve_dv_auto_match(self, options, info):
        """If DV color preset is 'auto', replace it with a concrete key
        based on the source transfer function. Modifies options in place."""
        key = options.get("color_preset_hdr", "")
        if key != "dolby_vision_auto":
            return
        src_trc = str((info or {}).get("color_transfer", "")).lower()
        if src_trc == "arib-std-b67":
            resolved = "dolby_vision_hlg"
        elif src_trc == "smpte2084":
            resolved = "dolby_vision_pq"
        else:
            print(f"[WARN] DV auto-match: unknown source transfer "
                  f"'{src_trc}'. Defaulting to Profile 8.1 (PQ).")
            resolved = "dolby_vision_pq"
        print(f"[INFO] DV auto-match resolved to: {resolved}")
        options["color_preset_hdr"] = resolved

    def _source_rpu_is_still_valid(self, options):
        """Return (valid, reasons). If the pipeline applies any
        transform that changes pixel luminance, a source RPU would
        describe the wrong pixels and cm_analyze must be re-run."""
        reasons = []
        if options.get("seek_start") is not None or options.get("seek_duration") is not None:
            reasons.append("the output is a segment of the source")
        res_key = str(options.get("resolution", "original")).lower()
        if res_key != "original":
            reasons.append(f"target resolution is {res_key}")
        if options.get("use_sharpening", False):
            reasons.append("sharpening is enabled")
        lut = str(options.get("lut_file", "")).strip()
        if lut and os.path.exists(lut) and _should_apply_hdr_to_sdr_lut(options):
            reasons.append("an HDR-to-SDR LUT is active")
        if options.get("burn_subtitles", False):
            reasons.append("subtitles are burned in")
        if options.get("title_burn_enabled", False):
            reasons.append("titles are burned in")
        if options.get("fruc", False):
            reasons.append("FRUC is enabled")
        if options.get("sdr_to_hdr", False):
            reasons.append("SDR-to-HDR conversion is on")
        orient = str(options.get("orientation", ""))
        if orient.startswith("hybrid"):
            reasons.append(f"orientation is {orient}")
        if (options.get("aspect_pixelate", False)
                or options.get("aspect_blur", False)
                or options.get("aspect_ambient", False)):
            reasons.append("a background effect is enabled")
        return (len(reasons) == 0), reasons

    def _try_extract_source_dv_rpu(self, source_path, work_dir, safe_base):
        """If source_path is HEVC and carries a Dolby Vision RPU
        track, demux to HEVC and extract the RPU with dovi_tool.
        Returns (True, rpu_path) on success, (False, None) otherwise.
        extract-rpu itself is the detection step: it fails cleanly
        when no RPU is present, so no container parsing is needed."""
        _cm_ok, _dv_ok = check_dolby_tools()
        if not _dv_ok:
            return False, None
        hevc_path = os.path.join(work_dir, f"{safe_base}_dv_probe.hevc")
        rpu_path = os.path.join(work_dir, f"{safe_base}_src.RPU.bin")
        _success = False
        try:
            # 1. Demux to Annex-B HEVC. MP4 and MKV store HEVC with
            #    length-prefixed NALs, so hevc_mp4toannexb is the
            #    right filter. If that fails, retry without the
            #    filter for raw .hevc sources.
            demux_cmd = [FFMPEG_CMD, "-y", "-hide_banner",
                         "-loglevel", "error",
                         "-i", source_path,
                         "-map", "0:v:0", "-c:v", "copy",
                         "-bsf:v", "hevc_mp4toannexb",
                         "-f", "hevc", hevc_path]
            result = subprocess.run(demux_cmd, capture_output=True,
                                    text=True, env=env, timeout=600)
            if result.returncode != 0:
                demux_cmd_alt = [FFMPEG_CMD, "-y", "-hide_banner",
                                 "-loglevel", "error",
                                 "-i", source_path,
                                 "-map", "0:v:0", "-c:v", "copy",
                                 "-f", "hevc", hevc_path]
                result = subprocess.run(demux_cmd_alt,
                                        capture_output=True, text=True,
                                        env=env, timeout=600)
            if (result.returncode != 0
                    or not os.path.exists(hevc_path)
                    or os.path.getsize(hevc_path) == 0):
                return False, None
            # 2. Try to extract. dovi_tool fails cleanly when no RPU
            #    is present, so this doubles as the detection step.
            extract_cmd = [DOVI_TOOL_CMD, "extract-rpu",
                           "-i", hevc_path, "-o", rpu_path]
            result = subprocess.run(extract_cmd, capture_output=True,
                                    text=True, env=env, timeout=600)
            if (result.returncode != 0
                    or not os.path.exists(rpu_path)
                    or os.path.getsize(rpu_path) == 0):
                return False, None
            register_temp_file(rpu_path)
            print(f"[INFO] Source already carries a Dolby Vision "
                  f"RPU; extracted to {os.path.basename(rpu_path)} "
                  f"({os.path.getsize(rpu_path)} bytes)")
            _success = True
            return True, rpu_path
        except Exception as e:
            print(f"[WARN] Source DV RPU extraction failed: {e}")
            return False, None
        finally:
            if os.path.exists(hevc_path):
                try:
                    cleanup_single_temp_file(hevc_path)
                except Exception:
                    pass
            if not _success and os.path.exists(rpu_path):
                try:
                    cleanup_single_temp_file(rpu_path)
                except Exception:
                    pass

    def _generate_dolby_vision_rpu(self, source_path, work_dir, options, info,
                                     basename_override=None):
        if basename_override:
            safe_base = re.sub(r'[\\/*?:"<>|]', "", basename_override).strip()
        else:
            base = os.path.splitext(os.path.basename(source_path))[0]
            safe_base = re.sub(r'[\\/*?:"<>|]', "", base).strip()
        xml_path = os.path.join(work_dir, f"{safe_base}.dolbyvision_metadata.xml")
        rpu_path = os.path.join(work_dir, f"{safe_base}.RPU.bin")

        # v8.38 DV SOURCE RPU REUSE
        # If the source already carries a Dolby Vision RPU, and the
        # pipeline does not alter pixel luminance between source and
        # output, extract the source RPU and skip cm_analyze. The
        # pixels described by the RPU must match the pixels that
        # actually play back, so any resize, sharpening, LUT,
        # subtitle burn-in, FRUC, SDR-to-HDR conversion, hybrid
        # stacking or background effect blocks reuse.
        _src_codec_v838 = str(info.get("codec_name", "")).lower()
        target_rate = job_frame_rate(options, info)
        if _src_codec_v838 == "hevc":
            _valid_v838, _reasons_v838 = self._source_rpu_is_still_valid(
                options)
            if _valid_v838:
                _has_src_rpu, _src_rpu_path = self._try_extract_source_dv_rpu(
                    source_path, work_dir, safe_base)
                if _has_src_rpu and _src_rpu_path:
                    return _src_rpu_path, None
            else:
                _reasons_str_v838 = "; ".join(_reasons_v838)
                print(f"[INFO] Skipping source DV RPU reuse "
                      f"({_reasons_str_v838}); re-analyzing with "
                      f"cm_analyze instead.")

        # cm_analyze 5.6.x (Dolby Content Analyzer) does NOT accept
        # HEVC elementary streams, MKV, or FFmpeg-produced MXF. Every
        # extension we've tried (.hevc, .265, .h265) fails with
        # "format for extension 'X' not found". The one input format
        # this pipeline can produce that cm_analyze accepts is raw
        # YUV420p10le with the frame geometry encoded in the filename:
        #     <name>_<W>x<H>_<bits>bit_<sub>p_<endian>.yuv
        # Confirmed working combination:
        #     filename: ..._1920x1080_10bit_420p_le.yuv
        #     --source-format "pq bt2020"
        # The YUV dump is large (~11 GB/30s @ 1080p10, ~44 GB @ 4K10)
        # and is deleted immediately after cm_analyze finishes.
        _w = int(info.get("width", 1920))
        _h = int(info.get("height", 1080))
        # v8.37 PRO-RES DIRECT HANDOFF
        # If the source is ProRes, cm_analyze can read it natively.
        # Skip the YUV dump: ~93 GB/10min at 1080p24, ~370 GB at 4K.
        # For non-ProRes sources, keep the YUV path and preflight.
        #
        # Trade-off: Dolby's ProRes decoder is not GPU accelerated
        # on Windows, so decode becomes CPU-bound. Analysis itself
        # remains CUDA-driven either way.
        _src_codec = str(info.get("codec_name", "")).lower()
        _is_prores = _src_codec == "prores"

        if _is_prores:
            _sk_start = options.get("seek_start")
            _sk_dur = options.get("seek_duration")
            _has_seek = (_sk_start is not None) or (_sk_dur is not None)
            if not _has_seek:
                # Full-file analysis: hand the source over directly.
                analysis_src = source_path
                print(f"[INFO] cm_analyze input: {os.path.basename(analysis_src)} "
                      f"(ProRes source, direct handoff)")
            else:
                # Chapter split: pre-trim to a ProRes temp file.
                # ProRes is all-intra, so -ss before -i is frame-exact.
                fd, _trimmed = tempfile.mkstemp(
                    suffix=".mov", prefix="vid_temp_dv_trim_",
                    dir=work_dir)
                os.close(fd)
                register_temp_file(_trimmed)
                trim_cmd = [FFMPEG_CMD, "-y", "-hide_banner",
                            "-loglevel", "error"]
                if _sk_start is not None:
                    trim_cmd.extend(["-ss", str(_sk_start)])
                trim_cmd.extend(["-i", source_path, "-map", "0:v:0",
                                 "-c:v", "copy", "-an", "-sn", "-dn"])
                if _sk_dur is not None:
                    trim_cmd.extend(["-t", str(_sk_dur)])
                trim_cmd.append(_trimmed)
                self.run_external_tool(trim_cmd,
                                       "ffmpeg ProRes trim for cm_analyze")
                analysis_src = _trimmed
                print(f"[INFO] cm_analyze input: {os.path.basename(analysis_src)} "
                      f"(ProRes trim, {_sk_start or 0:.1f}s + {_sk_dur or 0:.1f}s)")
        else:
            # v8.43 PRO-RES TRANSCODE FOR CM_ANALYZE
            # cm_analyze rejects every FFmpeg container (MKV, MP4, MOV
            # containing HEVC, MXF) but accepts ProRes .mov natively.
            # ProRes 422 LT is ~5% the size of a raw YUV dump: for
            # 19.6s @ 7680x1608 60fps that's ~2 GB instead of ~46 GB.
            analysis_src = os.path.join(
                work_dir, f"{safe_base}_cm_input.mov")
            _prores_cmd = [FFMPEG_CMD, "-y", "-hide_banner",
                           "-loglevel", "error"]
            _sk_start = options.get("seek_start")
            _sk_dur = options.get("seek_duration")
            if _sk_start is not None:
                _prores_cmd.extend(["-ss", str(_sk_start)])
            _prores_cmd.extend(["-i", source_path])
            if _sk_dur is not None:
                _prores_cmd.extend(["-t", str(_sk_dur)])
            _prores_cmd.extend([
                "-map", "0:v:0",
                "-vf", f"fps={target_rate}", "-r:v", target_rate, "-fps_mode:v", "cfr",
                "-c:v", "prores_ks",
                "-profile:v", "1",
                "-pix_fmt", "yuv422p10le",
                "-an", "-sn", "-dn",
                analysis_src,
            ])
            self.run_external_tool(
                _prores_cmd, "ffmpeg transcode to ProRes for cm_analyze")
            register_temp_file(analysis_src)
            _size_mb = os.path.getsize(analysis_src) / (1024 * 1024)
            print(f"[INFO] cm_analyze input: {os.path.basename(analysis_src)} "
                  f"(ProRes 422 LT, {_w}x{_h}, {_size_mb:.1f} MB)")

        fps = float(Fraction(target_rate))
        if abs(fps - round(fps)) < 1e-6:
            fps_arg = str(int(round(fps)))
        else:
            fps_arg = f"{fps:.6f}".rstrip("0").rstrip(".")

        w, h = info.get("width", 1920), info.get("height", 1080)
        aspect = w / h if h else 1.77778
        aspect_arg = f"{aspect:.6f}"

        mastering_id = str(options.get("dovi_mastering_id", DEFAULT_DOVI_MASTERING_ID))
        tuning = str(options.get("dovi_analysis_tuning", DEFAULT_DOVI_ANALYSIS_TUNING))

        color_key = options.get("color_preset_hdr", "dolby_vision_pq")
        color_info = COLOR_PRESET_LOOKUP.get(color_key, COLOR_PRESET_LOOKUP["dolby_vision_pq"])
        source_format = color_info.get("cm_source_format", "pq bt2020")
        print(f"[INFO] DV source format: {source_format} (from {color_key})")

        cmd = [CM_ANALYZE_CMD,
               "-m", mastering_id,
               "-r", fps_arg,
               "--aspect-ratios", aspect_arg, aspect_arg,
               "-b",
               "-l",
               "--source-format", source_format]
        if tuning not in ("", "-1"):
            cmd.extend(["--analysis-tuning", tuning])
        cmd.extend([analysis_src, xml_path])
        self.run_external_tool(cmd, "cm_analyze")

        cmd = [DOVI_TOOL_CMD, "generate", "--xml", xml_path, "-o", rpu_path]
        self.run_external_tool(cmd, "dovi_tool generate")

        # The YUV dump is large; delete it as soon as analysis is done.
        if analysis_src != source_path and os.path.exists(analysis_src):
            try:
                cleanup_single_temp_file(analysis_src)
            except Exception:
                pass

        return rpu_path, xml_path

    def _inject_dolby_vision_rpu(self, encoded_file, rpu_path, work_dir):
        try:
            import av
        except ImportError as exc:
            raise VideoProcessingError(
                "FFmpeg Dolby Vision injection needs PyAV to preserve video timestamps "
                "(install with python -m pip install av).") from exc
        base = os.path.splitext(os.path.basename(encoded_file))[0]
        safe_base = re.sub(r'[\\/*?:"<>|]', "", base).strip()
        final_mp4 = os.path.join(work_dir, f"{safe_base}.DV.mp4")
        with tempfile.TemporaryDirectory(prefix="vid_temp_dv_", dir=work_dir) as temp_dir:
            hevc_path = os.path.join(temp_dir, "original.hevc")
            dv_hevc = os.path.join(temp_dir, "injected.hevc")
            timed_video = os.path.join(temp_dir, "timed.mp4")
            cmd = [FFMPEG_CMD, "-y", "-i", encoded_file,
                   "-c:v", "copy", "-bsf:v", "hevc_mp4toannexb",
                   "-f", "hevc", hevc_path]
            self.run_external_tool(cmd, "ffmpeg extract HEVC")

            cmd = [DOVI_TOOL_CMD, "inject-rpu",
                   "-i", hevc_path, "--rpu-in", rpu_path, "-o", dv_hevc]
            self.run_external_tool(cmd, "dovi_tool inject-rpu")

            # An elementary HEVC stream has no container PTS/DTS. Assigning
            # timestamps in packet order breaks presentation order for B-frames.
            # RPU injection preserves access-unit order, so copy timing one-for-one.
            with av.open(encoded_file) as original, av.open(dv_hevc) as injected, av.open(timed_video, "w") as dst:
                src = original.streams.video[0]
                raw = injected.streams.video[0]
                video = dst.add_stream_from_template(raw)
                video.time_base = src.time_base
                timing = (p for p in original.demux(src) if p.size)
                packets = (p for p in injected.demux(raw) if p.size)
                for stamp, packet in zip(timing, packets, strict=True):
                    packet.stream = video
                    packet.time_base = stamp.time_base
                    packet.pts, packet.dts, packet.duration = stamp.pts, stamp.dts, stamp.duration
                    dst.mux(packet)
            cmd = [FFMPEG_CMD, "-y", "-copyts", "-i", timed_video, "-i", encoded_file,
                   "-map", "0:v", "-map", "1:a?", "-c", "copy", "-tag:v", "hvc1",
                   "-strict", "unofficial", "-movflags", "+faststart", final_mp4]
            self.run_external_tool(cmd, "ffmpeg remux DV MP4")

        return final_mp4

    def _attach_hdr_cube_lut(self, encoded_file, lut_path, output_dir, base_dir=None):
        """
        Losslessly remuxes encoded_file into Matroska (.mkv) attaching the .cube LUT
        file with mimetype=application/x-cube, per YouTube HDR custom downconversion specifications.
        """
        if not lut_path or not os.path.exists(lut_path):
            print(f"[WARN] HDR .cube LUT attachment skipped: file not found '{lut_path}'")
            return encoded_file

        base = os.path.splitext(encoded_file)[0]
        final_mkv = f"{base}.mkv"
        temp_encoded = f"{base}_raw_pre_lut{os.path.splitext(encoded_file)[1]}"
        try:
            if os.path.exists(temp_encoded):
                os.remove(temp_encoded)
            os.replace(encoded_file, temp_encoded)
        except Exception as e:
            raise VideoProcessingError(f"Failed to prepare video for LUT attachment: {e}")

        lut_filename = os.path.basename(lut_path)
        cmd = [
            FFMPEG_CMD, "-y",
            "-i", temp_encoded,
            "-map", "0",
            "-c", "copy",
            "-attach", lut_path,
            "-metadata:s:t:0", "mimetype=application/x-cube",
            "-metadata:s:t:0", f"filename={lut_filename}",
            final_mkv
        ]
        print(f"[INFO] Embedding HDR .cube LUT into Matroska container: {lut_filename}...")
        try:
            self.run_external_tool(cmd, "FFmpeg attach HDR LUT")
            if os.path.exists(temp_encoded):
                os.remove(temp_encoded)
            return final_mkv
        except Exception as e:
            if os.path.exists(temp_encoded) and not os.path.exists(encoded_file):
                os.replace(temp_encoded, encoded_file)
            raise VideoProcessingError(f"Failed to attach .cube LUT to HDR video: {e}")

    def _truehdr_preprocess(self, input_file, work_dir, options, info, subtitle_burn_path=None, base_dir=None):
        base = os.path.splitext(os.path.basename(input_file))[0]
        safe_base = re.sub(r'[\\/*?:"<>|]', "", base).strip() or "truehdr"
        out_path = os.path.join(work_dir, f"{safe_base}_truehdr_intermediate.mp4")

        working_res = str(options.get("sdr_to_hdr_working_res", "source")).lower()
        md = options.get("hdr_master_display", DEFAULT_HDR_MASTER_DISPLAY)
        cll = options.get("hdr_max_cll", DEFAULT_HDR_MAX_CLL)
        try:
            maxcll, maxfall = [x.strip() for x in cll.split(",")]
        except ValueError:
            maxcll, maxfall = "1000", "400"

        w = info.get("width", 1920)
        h = info.get("height", 1080)
        if working_res == "1080p" and (w != 1920 or h != 1080):
            res_str = "1920x1080"
        else:
            res_str = f"{w}x{h}"

        cmd = [NVENCC_CMD, "--avsw", "--codec", "hevc",
               "--output-depth", "10", "--profile", "main10"]
        if options.get("nvenc_intermediate_all_i", DEFAULT_NVENC_INTERMEDIATE_ALL_I):
            cmd.extend(["--gop-len", "1", "--bframes", "0"])
        th_c = options.get("truehdr_contrast", DEFAULT_TRUEHDR_CONTRAST)
        th_s = options.get("truehdr_saturation", DEFAULT_TRUEHDR_SATURATION)
        th_mg = options.get("truehdr_middlegray", DEFAULT_TRUEHDR_MIDDLEGRAY)

        if subtitle_burn_path:
            safe_sub = get_safe_filter_path(subtitle_burn_path, base_dir=base_dir or work_dir)
            cmd.extend(["--vpp-subburn", self.build_nvencc_subburn_arg(safe_sub, options)])

        cmd.extend([
               "--colorprim", "bt2020", "--transfer", "smpte2084",
               "--colormatrix", "bt2020nc",
               "--master-display", md, "--max-cll", f"{maxcll},{maxfall}",
               "--vpp-ngx-truehdr", f"contrast={th_c},saturation={th_s},middlegray={th_mg}",
               "--cqp", "12",
               "--audio-copy",
               "--output-res", res_str])
        # Respect chapter splitting so we don't re-encode the full
        # source for every chapter.
        # v8.40 EXACT-DURATION PIN (NVEncC muxer)
        # Same AAC-padding rationale as the FFmpeg path: without an
        # explicit output window, the container's mvhd reports the padded
        # audio length. --seek 0 --seekto N is NVEncC's equivalent of -t
        # and caps the output at N seconds regardless of codec padding.
        seek_start = options.get("seek_start")
        seek_duration = options.get("seek_duration")
        if seek_start is not None:
            cmd.extend(["--seek", str(seek_start)])
            if seek_duration is not None:
                seek_to = float(seek_start) + float(seek_duration)
                cmd.extend(["--seekto", f"{seek_to:.6f}"])
        else:
            _src_dur = get_file_duration(input_file)
            if _src_dur and _src_dur > 0:
                try:
                    _max_dur = float(options.get("max_duration", 0))
                except (TypeError, ValueError):
                    _max_dur = 0.0
                if _max_dur > 0 and _src_dur > _max_dur:
                    _src_dur = _max_dur
                cmd.extend(["--seek", "0", "--seekto", f"{_src_dur:.6f}"])
        cmd.extend(["-i", input_file, "--output", out_path])

        prepass_rate = info["frame_rate_ratio"] if options.get("fruc") else job_frame_rate(options, info)
        cmd.extend(["--avsync", "forcecfr", "--fps", prepass_rate])
        with self._cfr_reader_command(cmd, work_dir) as prepared:
            self.run_external_tool(prepared, "NVEncC TrueHDR")
        return out_path

    def _nvvfx_superres_preprocess(self, input_file, work_dir, options,
                                     target_w, target_h,
                                     algo=None, level=None, strength=None):
        """Run NVEncC nvvfx-superres (or ngx-vsr) to upscale the source
        to the target resolution. Video-only output; intended to be
        consumed by a subsequent FFmpeg preprocessor (filters, subs)
        and/or a final NVEncC encode pass.

        v8.29 multi-stage upgrade: instead of letting FFmpeg lanczos
        do the first 2x hop, we run superres twice, once per stage,
        so every pixel of every upscale was touched by the AI
        upscaler.

        v8.59: `algo` / `level` let the intermediate hop use its own
        algorithm and level (stage1_upscale_algo / stage1_upscale_level)
        instead of inheriting the main Upscale Algo controls, and
        `strength` carries the hop's superres-strength (None = omit the
        token entirely). The historical signature (no algo/level) still
        works and keeps the v8.29 behavior.
        """
        safe_base = re.sub(r'[\\/*?:"<>|]', "",
                           os.path.splitext(os.path.basename(input_file))[0]).strip() or "sr"
        out_path = os.path.join(work_dir, f"{safe_base}_sr_intermediate.mkv")

        upscale_algo = algo or options.get("upscale_algo", DEFAULT_UPSCALE_ALGO)
        if level is None:
            level = resolve_stage_upscale_level(options, "stage1_upscale_level",
                                                upscale_algo)
        if strength is None:
            strength = resolve_stage_upscale_strength(
                options, "stage1_upscale_strength", upscale_algo)
        resize_algo = format_stage_resize_algo(upscale_algo, level, strength)
        if (upscale_algo == "nvvfx-superres" and strength is not None
                and str(level) == "1"):
            print(f"[WARN] superres-mode=1 (Performance-priority) with "
                  f"superres-strength={strength}: strength is documented "
                  f"for Quality-priority mode (mode 0).")

        aspect_mode = options.get("aspect_mode", "pad")
        output_res = f"{target_w}x{target_h}"
        if aspect_mode == "pad":
            output_res = f"{output_res},preserve_aspect_ratio=decrease"
        elif aspect_mode == "crop":
            output_res = f"{output_res},preserve_aspect_ratio=increase"
        # stretch = no mode specifier

        _fmt = options.get("output_format", "")
        is_hdr_output = _fmt in ("hdr", "dolby_vision")
        color_preset_key = (options.get("color_preset_hdr") if is_hdr_output
                            else options.get("color_preset_sdr",
                                                    DEFAULT_COLOR_PRESET_SDR))
        color_info = COLOR_PRESET_LOOKUP.get(color_preset_key,
                                              COLOR_PRESET_LOOKUP["bt709"])
        # When TrueHDR already ran in a dedicated preprocessor pass, the
        # input to this prepass is HDR. Use the output color preset for
        # tagging instead of forcing BT.709.
        if (options.get("sdr_to_hdr", False)
                and not options.get("_truehdr_preprocessed", False)):
            src_prim, src_trc, src_matrix = "bt709", "bt709", "bt709"
        else:
            src_prim = color_info["primaries"]
            src_trc = color_info["trc"]
            src_matrix = color_info["matrix"]

        # v8.35 SUPERRES FULL FIX: pick the reader mode from the source
        # codec, matching construct_nvencc_command(). NVDEC only
        # accelerates H.264/HEVC/AV1/VP9/MPEG-2/VC-1, so ProRes,
        # DNxHR and other mezzanine codecs must use --avsw.
        _src_info = get_video_info(input_file)
        _cuvid_codecs = {"h264", "hevc", "av1", "vp9",
                         "mpeg1", "mpeg2", "vc1", "vp8", "mjpeg"}
        _src_codec = str(_src_info.get("codec_name", "")).lower()
        _use_avsw = _src_codec not in _cuvid_codecs

        # v8.53 AV1-INTERMEDIATE OPTION
        # Match the intermediate codec to the final output codec when
        # that codec is AV1. NVENC AV1 is significantly slower than
        # NVENC HEVC (2.5-4x on consumer RTX), but some workflows
        # prefer codec consistency between transients and output.
        # The intermediate is near-lossless (CQP 12) either way, so
        # the pixel result is unchanged.
        _job_codec = str(options.get("video_codec", "h264")).lower()
        if _job_codec == "av1":
            _inter_codec = "av1"
            _inter_codec_args = ["--output-depth", "10"]
        else:
            _inter_codec = "hevc"
            _inter_codec_args = ["--output-depth", "10", "--profile", "main10"]
        cmd = [NVENCC_CMD, "--avsw" if _use_avsw else "--avhw",
               "--codec", _inter_codec]
        prepass_rate = _src_info["frame_rate_ratio"] if options.get("fruc") else job_frame_rate(options, _src_info)
        cmd.extend(["--avsync", "forcecfr", "--fps", prepass_rate])
        cmd.extend(_inter_codec_args)
        if options.get("nvenc_intermediate_all_i", DEFAULT_NVENC_INTERMEDIATE_ALL_I):
            cmd.extend(["--gop-len", "1", "--bframes", "0"])
        cmd.extend([
               "--colorprim", src_prim, "--transfer", src_trc,
               "--colormatrix", src_matrix])
        if _should_apply_hdr_to_sdr_lut(options, _src_info):
            lut_path = os.path.abspath(options.get("lut_file", DEFAULT_LUT_PATH))
            print(f"[INFO] NVEncC SuperRes prepass applying HDR-to-SDR LUT: {os.path.basename(lut_path)}")
            cmd.extend(["--vpp-colorspace", f"matrix=bt2020nc:bt709,lut3d={lut_path},lut3d_interp=tetrahedral"])
        cmd.extend([
               "--vpp-resize", resize_algo,
               "--output-res", output_res,
               "--cqp", "12",
               "--audio-copy",
               "-i", input_file, "--output", out_path])

        with self._cfr_reader_command(cmd, work_dir) as prepared:
            self.run_external_tool(prepared, "NVEncC SuperRes preprocessor")
        return out_path

    def construct_ffmpeg_audio_prepass(self, input_file, output_audio, options,
                                         seek_start=None, seek_duration=None,
                                         base_dir=None):
        cmd = [FFMPEG_CMD, "-y"]
        if seek_start is not None:
            cmd.extend(["-ss", str(seek_start)])
        cmd.extend(["-i", input_file])
        if seek_duration is not None:
            cmd.extend(["-t", str(seek_duration)])
        cmd.extend(["-vn", "-sn", "-dn"])
        audio_cmd_parts, stream_groups = self.build_audio_segment(
            input_file, options, base_dir=base_dir,
            loudnorm_stats=options.get("_loudnorm_stats"))
        cmd.extend(audio_cmd_parts)
        if stream_groups:
            cmd.extend(stream_groups)
        cmd.append(output_audio)
        return cmd

    def construct_ffmpeg_command(self, job, output_file, orientation, ass_burn_path=None,
                                 options=None, title_ass_path=None, encoder_backend="ffmpeg",
                                 base_dir=None, hybrid_layout_info=None):
        """Build the graph; optional original-pair metadata keeps AI layout fixed."""
        options = options or job['options']
        file_path = job['video_path']
        if orientation == "hybrid-duo (dual source)":
            file_path, bot_path = self._resolve_hybrid_source_paths(file_path, options)
        info = get_video_info(file_path)
        target_rate = job_frame_rate(options, info)
        decoder_available, _ = check_decoder_availability(info["codec_name"])
        decoder_map = {"h264": "h264_cuvid", "hevc": "hevc_cuvid",
                       "av1": "av1_cuvid", "vp9": "vp9_cuvid"}
        decoder = (decoder_map.get(info["codec_name"], info["codec_name"])
                   if decoder_available else info["codec_name"])
        use_cuda_decoder = "_cuvid" in decoder
        seek_start = options.get("seek_start")
        seek_duration = options.get("seek_duration")
        cmd = [FFMPEG_CMD, "-y", "-hide_banner"]
        if seek_start is not None:
            cmd.extend(["-ss", str(seek_start)])
        cmd += (["-hwaccel", "cuda", "-hwaccel_output_format",
                 "cuda"] if use_cuda_decoder else []) + ["-c:v", decoder, "-i", file_path]
        info_bot = None
        use_cuda_decoder_bot = False
        if orientation == "hybrid-duo (dual source)":
            info_bot = get_video_info(bot_path)
            decoder_available_bot, _ = check_decoder_availability(info_bot["codec_name"])
            decoder_bot = (decoder_map.get(info_bot["codec_name"], info_bot["codec_name"])
                           if decoder_available_bot else info_bot["codec_name"])
            use_cuda_decoder_bot = "_cuvid" in decoder_bot
            if seek_start is not None:
                cmd.extend(["-ss", str(seek_start)])
            cmd += (["-hwaccel", "cuda", "-hwaccel_output_format",
                     "cuda"] if use_cuda_decoder_bot else []) + ["-c:v", decoder_bot, "-i", bot_path]
        if seek_duration is not None:
            cmd.extend(["-t", str(seek_duration)])
        _fmt = options.get("output_format", "")
        is_dv_output = (_fmt == "dolby_vision")
        filter_complex_parts = []
        is_hdr_output = _fmt in ("hdr", "dolby_vision")
        is_cpu_encode = (options.get("encoder_family") == "cpu_software")
        _defer_lut_to_nvencc = (
            encoder_backend == "preprocess"
            and _can_defer_hdr_to_sdr_lut_to_nvencc(options, info, info_bot, orientation)
        )
        apply_hdr2sdr_lut = (
            False if _defer_lut_to_nvencc
            else _should_apply_hdr_to_sdr_lut(options, info, info_bot)
        )
        chroma = _normalize_chroma_code(options.get("chroma_subsampling", "420"))
        cuda_work_fmt = "p010le" if (is_hdr_output or info.get("bit_depth") == 10 or apply_hdr2sdr_lut or _defer_lut_to_nvencc) else "nv12"
        color_preset_key = (options.get("color_preset_hdr", DEFAULT_COLOR_PRESET_HDR)
                            if (is_hdr_output or _defer_lut_to_nvencc)
                            else options.get("color_preset_sdr", DEFAULT_COLOR_PRESET_SDR))
        color_info = COLOR_PRESET_LOOKUP.get(
            color_preset_key,
            COLOR_PRESET_LOOKUP["bt2020_pq" if (is_hdr_output or _defer_lut_to_nvencc) else "bt709"]
        )
        # Local aliases so the f-strings below can interpolate the
        # resolved color tags without nested quotes.
        _cp_fix = color_info["primaries"]
        _ct_fix = color_info["trc"]
        _cm_fix = color_info["matrix"]
        _r_fix = color_info["range_ffmpeg"]
        use_cpu_scaling = (chroma != "420")
        if is_hdr_output or _defer_lut_to_nvencc or (encoder_backend == "preprocess" and info["bit_depth"] == 10):
            out_bit_depth = 10
        else:
            out_bit_depth = 8
        if chroma != "420" and not is_cpu_encode:
            chroma = "420"
            use_cpu_scaling = False
        if use_cpu_scaling and orientation in ("hybrid (stacked)", "hybrid-duo (dual source)"):
            raise VideoProcessingError(
                "Chroma subsampling other than 4:2:0 is not supported in Hybrid modes "
                "(GPU stacking filters require 4:2:0).")
        target_cpu_pix_fmt = self._chroma_to_pix_fmt(chroma, out_bit_depth)
        # ---- GPU-needed predicate ----
        # Detect whether the pipeline actually requires GPU-resident
        # frames. If it does not, skip the hwupload/hwdownload ping-pong
        # and keep everything in the decoder's native CPU format. For
        # ProRes / DNxHR 4:2:2 sources this also preserves chroma through
        # the filter chain instead of forcing a 4:2:2 -> 4:2:0 downconvert
        # at hwupload and a fake upsample back at hwdownload.
        _is_hybrid = orientation in ("hybrid (stacked)", "hybrid-duo (dual source)")
        _is_original_orientation = (orientation == "original")
        _res_key_raw = options.get("resolution", "original")
        _res_key_norm = str(_res_key_raw).lower() if _res_key_raw else "original"
        _has_bg_effect = bool(
            options.get("aspect_pixelate", False)
            or options.get("aspect_blur", False)
            or options.get("aspect_ambient", False)
        )
        # For hybrid jobs whose sources are not CUDA-decodable, do the
        # per-block scaling on the CPU. scale_cuda only accepts p010le or
        # nv12 (both 4:2:0), so going through it would discard the 4:2:2
        # chroma that ProRes / DNxHR carry.
        _use_cpu_hybrid = False
        if _is_hybrid:
            if orientation == "hybrid-duo (dual source)":
                _use_cpu_hybrid = (not use_cuda_decoder) and (not use_cuda_decoder_bot)
            else:
                _use_cpu_hybrid = not use_cuda_decoder
        if use_cpu_scaling:
            _needs_gpu_scale = False
        elif _is_hybrid:
            _needs_gpu_scale = not _use_cpu_hybrid
        elif (_is_original_orientation and _res_key_norm == "original"
              and not _has_bg_effect):
            _needs_gpu_scale = False
        else:
            _needs_gpu_scale = True
        _skip_cuda_upload = not _needs_gpu_scale

        if _skip_cuda_upload:
            if use_cuda_decoder:
                filter_complex_parts.append(f"[0:v]hwdownload,format={cuda_work_fmt}[v_cpu_in]")
                cuda_video_in = "[v_cpu_in]"
            else:
                cuda_video_in = "[0:v]"
        else:
            if not use_cuda_decoder:
                filter_complex_parts.append(f"[0:v]format={cuda_work_fmt},hwupload_cuda[v_cuda_in]")
                cuda_video_in = "[v_cuda_in]"
            else:
                cuda_video_in = "[0:v]"
        cuda_video_in_top = cuda_video_in
        cuda_video_in_bot = None
        if orientation == "hybrid-duo (dual source)":
            if _use_cpu_hybrid:
                # Both legs already on CPU in native format.
                cuda_video_in_bot = "[1:v]"
            elif not use_cuda_decoder_bot:
                filter_complex_parts.append(
                    f"[1:v]format={cuda_work_fmt},hwupload_cuda[v_cuda_in_bot]")
                cuda_video_in_bot = "[v_cuda_in_bot]"
            else:
                cuda_video_in_bot = "[1:v]"
        # v8.59 MULTI-STAGE INTERMEDIATE ALGORITHM
        # `upscale_algo` here stays the MAIN control: when one of the
        # stages inherits it, that is exactly what the FFmpeg scale step
        # must use. The multi-stage plan then refines it:
        #   * stage 1 AI     -> FFmpeg only touches filtering, the
        #                       intermediate size is already reached by
        #                       the NVEncC prepass (v8.29 behavior).
        #   * stage 1 class. -> FFmpeg performs that hop, so it must use
        #                       stage1_upscale_algo instead of lanczos.
        #   * stage 2 AI     -> NVEncC resizes; FFmpeg must not.
        _ms_plan = options.get("_multi_stage_plan") or {}
        _ms_algo1 = _ms_plan.get("algo1")
        _ms_algo2 = _ms_plan.get("algo2")
        upscale_algo = options.get("upscale_algo")
        use_nvencc_resize = (encoder_backend == "preprocess" and
                             (upscale_algo in ["nvvfx-superres", "ngx-vsr"]
                              or _ms_algo2 in AI_UPSCALE_ALGOS))
        ffmpeg_upscale_algo = (upscale_algo if upscale_algo in
                               CLASSICAL_UPSCALE_ALGOS
                               else DEFAULT_UPSCALE_ALGO)
        if options.get("_preproc_scale_override"):
            if _ms_algo1 in CLASSICAL_UPSCALE_ALGOS:
                # The FFmpeg pre-scale IS stage 1, so honor its choice.
                ffmpeg_upscale_algo = _ms_algo1
            elif _ms_algo1 in AI_UPSCALE_ALGOS:
                # The NVEncC prepass already reached the intermediate
                # size; this scale is a near-no-op. Lanczos keeps the
                # historical v8.29 behavior for any residual resampling.
                ffmpeg_upscale_algo = "lanczos"
            else:
                ffmpeg_upscale_algo = "lanczos"
        eff_w, eff_h = None, None
        video_out_tag = "0:v:0"
        audio_cmd_parts, audio_stream_groups = self.build_audio_segment(
            file_path, options, base_dir=base_dir,
            loudnorm_stats=options.get("_loudnorm_stats"))
        audio_fc_str = ""
        try:
            audio_fc_index = audio_cmd_parts.index("-filter_complex")
            audio_fc_str = audio_cmd_parts.pop(audio_fc_index + 1)
            audio_cmd_parts.pop(audio_fc_index)
        except ValueError:
            pass
        if orientation in ["hybrid (stacked)", "hybrid-duo (dual source)"]:
            # Layout always uses the original, unswapped pair. Actual frame
            # metadata and tags below follow the source routed into each slot.
            layout_info, layout_info_bot = hybrid_layout_info or (info, info_bot)
            top_source_info = info
            bot_source_info = info_bot if info_bot is not None else info
            if _hybrid_sources_swapped(options, orientation):
                cuda_video_in_top, cuda_video_in_bot = cuda_video_in_bot, cuda_video_in_top
                top_source_info, bot_source_info = bot_source_info, top_source_info
            # v8.35 SUPERRES FULL FIX: when the multi-stage superres
            # prepass has already built the legs at half-block size,
            # the FFmpeg stage must target half the final canvas. The
            # NVEncC final pass will superres 2x to close the gap.
            _ffmpeg_stage_ov = options.get("_preproc_scale_override") if encoder_backend == "preprocess" else None
            if _ffmpeg_stage_ov:
                target_w, total_h = _ffmpeg_stage_ov
            else:
                target_w, total_h = self.compute_target_resolution_for_options(
                    options, layout_info, orientation, info_bot=layout_info_bot)
            eff_layout = self._resolve_hybrid_layout(options)
            _hybrid_block_offset_units = str(options.get(
                "hybrid_block_offset_units",
                DEFAULT_HYBRID_BLOCK_OFFSET_UNITS)).lower()

            def _hybrid_scale_filter(w, h, force_ar=None):
                """Build the block scale filter. Uses CPU swscale when
                _use_cpu_hybrid is set (non-CUDA-decodable sources like
                ProRes/DNxHR, so we do not force a 4:2:2 -> 4:2:0 chroma
                downconvert at hwupload); otherwise uses scale_cuda."""
                if _use_cpu_hybrid:
                    _fl = self._chroma_cpu_scale_flags(ffmpeg_upscale_algo)
                    s = f"scale=w={w}:h={h}:flags={_fl}"
                else:
                    s = (f"scale_cuda=w={w}:h={h}:interp_algo={_normalize_cuda_interp_algo(ffmpeg_upscale_algo)}"
                         f":format={cuda_work_fmt}")
                if force_ar:
                    s += f":force_original_aspect_ratio={force_ar}"
                return s

            def get_block_filters(aspect_str, mode, upscale_algo, block_w, block_h,
                                  src_info=None, offset_x=0, offset_y=0,
                                  pad_color_hex="#000000", zoom=1.0, units="px"):
                """v8.45 per-block handling.

                Modes: crop / pad / stretch / smart.
                Offsets apply to Crop and Pad only. Zoom applies to Crop only.
                Smart auto-selects Pad or Crop based on the aspect mismatch.
                """
                if not aspect_str:
                    raise VideoProcessingError("Missing Aspect Ratio setting in preset (Hybrid block).")
                if not mode:
                    raise VideoProcessingError("Missing Mode setting in preset (Hybrid block).")
                if not upscale_algo:
                    raise VideoProcessingError("Missing Upscale Algorithm setting in preset.")
                # Resolve "smart" -> concrete mode from src/target aspect mismatch.
                if mode == "smart":
                    mode = "pad"
                    if src_info and src_info.get("width") and src_info.get("height"):
                        try:
                            _sw = float(src_info["width"])
                            _sh = float(src_info["height"])
                            if _sw > 0 and _sh > 0 and block_w > 0 and block_h > 0:
                                _src_ar = _sw / _sh
                                _tgt_ar = float(block_w) / float(block_h)
                                _ratio = max(_src_ar, _tgt_ar) / min(_src_ar, _tgt_ar)
                                mode = "pad" if _ratio < 1.5 else "crop"
                        except Exception:
                            pass
                # Sanitize offsets to even integers.
                try:
                    _ox_raw = float(offset_x)
                except Exception:
                    _ox_raw = 0.0
                try:
                    _oy_raw = float(offset_y)
                except Exception:
                    _oy_raw = 0.0
                # v8.51: unit-aware conversion. Frac is relative to
                # the block's own width / height.
                if units == "frac":
                    _ox = int(round(_ox_raw * block_w))
                    _oy = int(round(_oy_raw * block_h))
                else:
                    _blk_scale = compute_resolution_scale_factor(target_w, total_h, options)
                    _ox = int(round(_ox_raw * _blk_scale))
                    _oy = int(round(_oy_raw * _blk_scale))
                _ox = (_ox // 2) * 2
                _oy = (_oy // 2) * 2
                # Effective source aspect ratio, or None if unknown.
                _src_ar = None
                if src_info and src_info.get("width") and src_info.get("height"):
                    try:
                        _sw = float(src_info["width"])
                        _sh = float(src_info["height"])
                        if _sw > 0 and _sh > 0:
                            _src_ar = _sw / _sh
                    except Exception:
                        _src_ar = None
                # --- STRETCH: exact target, no offsets, no pad ---
                if mode == "stretch":
                    scale = _hybrid_scale_filter(block_w, block_h)
                    return scale, "", block_w, block_h
                # --- CROP: scale up to cover, then cut ---
                if mode == "crop":
                    try:
                        _z = float(zoom)
                    except Exception:
                        _z = 1.0
                    if _z < 1.0:
                        _z = 1.0
                    zw = max(2, (int(block_w * _z) // 2) * 2)
                    zh = max(2, (int(block_h * _z) // 2) * 2)
                    fit_w, fit_h = zw, zh
                    if _src_ar:
                        _tgt_ar = float(zw) / float(zh)
                        if _src_ar > _tgt_ar:
                            fit_w = max(zw, (int(round(zh * _src_ar)) // 2) * 2)
                            fit_h = zh
                        else:
                            fit_h = max(zh, (int(round(zw / _src_ar)) // 2) * 2)
                            fit_w = zw
                    max_ox = max(0, (fit_w - block_w) // 2)
                    max_oy = max(0, (fit_h - block_h) // 2)
                    ox = max(-max_ox, min(max_ox, _ox))
                    oy = max(-max_oy, min(max_oy, _oy))
                    crop_x = (fit_w - block_w) // 2 + ox
                    crop_y = (fit_h - block_h) // 2 + oy
                    crop_x = max(0, min(fit_w - block_w, crop_x))
                    crop_y = max(0, min(fit_h - block_h, crop_y))
                    crop_x = (crop_x // 2) * 2
                    crop_y = (crop_y // 2) * 2
                    vf = _hybrid_scale_filter(zw, zh, force_ar="increase")
                    cpu = f"crop={block_w}:{block_h}:{crop_x}:{crop_y}"
                    return vf, cpu, zw, zh
                # --- PAD: scale down to fit, then pad ---
                if mode == "pad":
                    fit_w, fit_h = block_w, block_h
                    if _src_ar:
                        _tgt_ar = float(block_w) / float(block_h)
                        if _src_ar > _tgt_ar:
                            fit_w = block_w
                            fit_h = max(2, (int(round(block_w / _src_ar)) // 2) * 2)
                        else:
                            fit_h = block_h
                            fit_w = max(2, (int(round(block_h * _src_ar)) // 2) * 2)
                    max_ox = max(0, (block_w - fit_w) // 2)
                    max_oy = max(0, (block_h - fit_h) // 2)
                    ox = max(-max_ox, min(max_ox, _ox))
                    oy = max(-max_oy, min(max_oy, _oy))
                    pad_x = (block_w - fit_w) // 2 + ox
                    pad_y = (block_h - fit_h) // 2 + oy
                    pad_x = max(0, min(block_w - fit_w, pad_x))
                    pad_y = max(0, min(block_h - fit_h, pad_y))
                    pad_x = (pad_x // 2) * 2
                    pad_y = (pad_y // 2) * 2
                    scale = _hybrid_scale_filter(block_w, block_h, force_ar="decrease")
                    cpu = f"pad={block_w}:{block_h}:{pad_x}:{pad_y}:{pad_color_hex}"
                    return scale, cpu, block_w, block_h
                raise VideoProcessingError(f"Unknown hybrid block mode: {mode}")

            safe_algo = ffmpeg_upscale_algo
            if not safe_algo:
                raise VideoProcessingError("Upscale algorithm not specified in preset.")
            _layout = self._compute_hybrid_layout(
                options, layout_info, layout_info_bot, orientation, target_w, total_h,
                verbose=True)
            _cp_filter = _layout["cp_filter"]
            _top_pad_c = options.get("hybrid_top_pad_color", DEFAULT_HYBRID_TOP_PAD_COLOR)
            _bot_pad_c = options.get("hybrid_bottom_pad_color", DEFAULT_HYBRID_BOTTOM_PAD_COLOR)
            _top_z = options.get("hybrid_top_zoom", DEFAULT_HYBRID_TOP_ZOOM)
            _bot_z = options.get("hybrid_bottom_zoom", DEFAULT_HYBRID_BOTTOM_ZOOM)
            _top_ox = options.get("hybrid_top_offset_x", DEFAULT_HYBRID_TOP_OFFSET_X)
            _top_oy = options.get("hybrid_top_offset_y", DEFAULT_HYBRID_TOP_OFFSET_Y)
            _bot_ox = options.get("hybrid_bottom_offset_x", DEFAULT_HYBRID_BOTTOM_OFFSET_X)
            _bot_oy = options.get("hybrid_bottom_offset_y", DEFAULT_HYBRID_BOTTOM_OFFSET_Y)
            if eff_layout == "side_by_side":
                left_aspect = options.get('hybrid_top_aspect')
                right_aspect = options.get('hybrid_bottom_aspect')
                left_w = _layout["top_w"]
                right_w = _layout["bot_w"]
                target_w = _layout["canvas_w"]
                total_h = _layout["canvas_h"]
                top_vf, top_cpu, _, _ = get_block_filters(
                    left_aspect, options.get('hybrid_top_mode'), safe_algo, left_w, total_h,
                    src_info=top_source_info, offset_x=_top_ox, offset_y=_top_oy,
                    pad_color_hex=_top_pad_c, zoom=_top_z,
                    units=_hybrid_block_offset_units)
                bot_vf, bot_cpu, _, _ = get_block_filters(
                    right_aspect, options.get('hybrid_bottom_mode'), safe_algo, right_w, total_h,
                    src_info=bot_source_info, offset_x=_bot_ox, offset_y=_bot_oy,
                    pad_color_hex=_bot_pad_c, zoom=_bot_z,
                    units=_hybrid_block_offset_units)
                stack_filter = "hstack=inputs=2[stacked]"
            else:
                top_aspect = options.get('hybrid_top_aspect')
                bot_aspect = options.get('hybrid_bottom_aspect')
                top_h = _layout["top_h"]
                bot_h = _layout["bot_h"]
                target_w = _layout["canvas_w"]
                total_h = _layout["canvas_h"]
                top_vf, top_cpu, _, _ = get_block_filters(
                    top_aspect, options.get('hybrid_top_mode'), safe_algo, target_w, top_h,
                    src_info=top_source_info, offset_x=_top_ox, offset_y=_top_oy,
                    pad_color_hex=_top_pad_c, zoom=_top_z,
                    units=_hybrid_block_offset_units)
                bot_vf, bot_cpu, _, _ = get_block_filters(
                    bot_aspect, options.get('hybrid_bottom_mode'), safe_algo, target_w, bot_h,
                    src_info=bot_source_info, offset_x=_bot_ox, offset_y=_bot_oy,
                    pad_color_hex=_bot_pad_c, zoom=_bot_z,
                    units=_hybrid_block_offset_units)
                stack_filter = "vstack=inputs=2[stacked]"
            cpu_pix_fmt = cuda_work_fmt
            cpu_chain = []
            if _cp_filter:
                # Pad the composite before any CPU filter so subtitles /
                # sharpening / LUT see the final canvas dimensions.
                cpu_chain.append(_cp_filter)
            if apply_hdr2sdr_lut:
                safe_lut = escape_ffmpeg_filter_path(options.get("lut_file", DEFAULT_LUT_PATH), base_dir=base_dir)
                _lut_expr = (
                    f"scale=in_color_matrix=bt2020:out_color_matrix=bt709,format=rgb48le,"
                    f"lut3d=file={safe_lut}:interp=tetrahedral,"
                    f"scale=in_color_matrix=bt709:out_color_matrix=bt709,format={cuda_work_fmt},"
                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix}"
                )
                _top_is_hdr = bool(top_source_info.get("is_hdr"))
                _bot_is_hdr = bool(bot_source_info.get("is_hdr"))
                if _top_is_hdr and _bot_is_hdr:
                    cpu_chain.append(_lut_expr)
                elif _top_is_hdr:
                    top_cpu = f"{top_cpu},{_lut_expr}" if top_cpu else _lut_expr
                elif _bot_is_hdr:
                    bot_cpu = f"{bot_cpu},{_lut_expr}" if bot_cpu else _lut_expr
            cpu_chain.append(
                f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix}"
            )
            if options.get("fruc"):
                cpu_chain.append(f"minterpolate=fps={target_rate}")
            if options.get("use_sharpening"):
                algo = options.get("sharpening_algo")
                strength = options.get("sharpening_strength", "0.5")
                if algo == "cas":
                    cpu_chain.append(f"cas=strength={strength}")
                else:
                    cpu_chain.append(f"unsharp=luma_msize_x=3:luma_msize_y=3:luma_amount={strength}")
            if options.get("ffmpeg_denoise_vulkan"):
                cpu_chain.append(f"hwupload=vulkan,nlmeans_vulkan,hwdownload,format={cuda_work_fmt}")
            if info.get("is_interlaced"):
                cpu_chain.insert(0, "yadif=mode=send_frame:parity=auto:deint=all")
            if ass_burn_path:
                safe_ass = escape_ffmpeg_filter_path(ass_burn_path, base_dir=base_dir)
                cpu_chain.append(f"subtitles=filename={safe_ass}")
            if title_ass_path:
                safe_title_ass = escape_ffmpeg_filter_path(title_ass_path, base_dir=base_dir)
                cpu_chain.append(f"subtitles=filename={safe_title_ass}")
            if is_cpu_encode or encoder_backend == "preprocess":
                cpu_chain.append(f"format={target_cpu_pix_fmt}")
            elif not is_hdr_output:
                cpu_chain.append("format=nv12")
            if True:  # v8.39 patched
                final_v_out = (f"[stacked]{','.join(filter(None, cpu_chain))}[v_out]"
                               if cpu_chain else "[stacked]null[v_out]")
            else:
                final_v_out = (f"[stacked]{','.join(filter(None, cpu_chain))},hwupload_cuda[v_out]"
                               if cpu_chain else "[stacked]hwupload_cuda[v_out]")
            if orientation == "hybrid-duo (dual source)":
                video_fc_parts = [f"{cuda_video_in_top}{top_vf}[v_top_out]",
                                  f"{cuda_video_in_bot}{bot_vf}[v_bot_out]"]
            else:
                video_fc_parts = [f"{cuda_video_in}split=2[v_top_in][v_bot_in]",
                                  f"[v_top_in]{top_vf}[v_top_out]",
                                  f"[v_bot_in]{bot_vf}[v_bot_out]"]
            if _use_cpu_hybrid:
                # Frames are already on CPU in the source's native 4:2:2
                # format. No hwdownload, no CUDA format= on the setparams
                # line; crop/pad run in the source format and the stack
                # preserves it.
                video_fc_parts.extend([
                    f"[v_top_out]setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},{top_cpu}[cpu_top]",
                    f"[v_bot_out]setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},{bot_cpu}[cpu_bot]",
                    f"[cpu_top][cpu_bot]{stack_filter}", final_v_out])
            else:
                video_fc_parts.extend([
                    f"[v_top_out]hwdownload,format={cpu_pix_fmt},"
                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},{top_cpu}[cpu_top]",
                    f"[v_bot_out]hwdownload,format={cpu_pix_fmt},"
                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},{bot_cpu}[cpu_bot]",
                    f"[cpu_top][cpu_bot]{stack_filter}", final_v_out])
            filter_complex_parts.extend(video_fc_parts)
            video_out_tag = "[v_out]"
        else:
            vf_filters, cpu_filters = [], []
            video_in_tag = cuda_video_in
            if orientation == "original":
                target_w, target_h = info["width"], info["height"]
                res_key = options.get('resolution')
                if res_key and res_key.lower() != "original":
                    safe_algo = ffmpeg_upscale_algo
                    if not safe_algo:
                        raise VideoProcessingError("Upscale algorithm not specified in preset.")
                    target_w, target_h = compute_original_target_resolution(res_key, info)
                    if not target_w or not target_h:
                        raise VideoProcessingError(f"Invalid resolution '{res_key}' for original mode.")
                    if encoder_backend == "preprocess":
                        _ov = options.get("_preproc_scale_override")
                        if _ov:
                            target_w, target_h = _ov
                    if use_cpu_scaling:
                        vf_filters.append(
                            f"scale=w={target_w}:h={target_h}:"
                            f"flags={self._chroma_cpu_scale_flags(ffmpeg_upscale_algo)}")
                    elif (not (use_nvencc_resize and options.get("aspect_mode") == "stretch")
                          or options.get("_preproc_scale_override")):
                        vf_filters.append(
                            f"scale_cuda=w={target_w}:h={target_h}:interp_algo={_normalize_cuda_interp_algo(safe_algo)}"
                            f":format={cuda_work_fmt}")
                    else:
                        target_w, target_h = info["width"], info["height"]
            else:
                res_key = options.get('resolution')
                if orientation == "vertical":
                    aspect_str = options.get('vertical_aspect')
                    if not aspect_str:
                        raise VideoProcessingError("Missing 'Vertical Aspect Ratio' in preset.")
                else:
                    aspect_str = options.get('horizontal_aspect')
                    if not aspect_str:
                        raise VideoProcessingError("Missing 'Horizontal Aspect Ratio' in preset.")
                _valid_res_keys = {"144p", "240p", "360p", "480p", "720p", "1080p", "2160p", "4320p", "HD", "4k", "8k", "original"}
                if not res_key or (res_key not in _valid_res_keys and str(res_key).lower() != "original"):
                    raise VideoProcessingError(
                        f"Invalid resolution '{res_key}' for {orientation} mode.")
                try:
                    num, den = map(int, aspect_str.split(':'))
                except (ValueError, AttributeError):
                    raise VideoProcessingError(
                        f"Invalid aspect ratio format: '{aspect_str}'. Expected 'num:den'.")
                ox = options.get("video_offset_x", "0")
                oy = options.get("video_offset_y", "0")
                target_w, target_h = self.compute_target_resolution_for_options(
                    options, info, orientation)
                # Multi-stage superres override: the FFmpeg preprocessor
                # outputs at half the final target so NVEncC superres can
                # complete the upscale in a single 2x pass.
                if encoder_backend == "preprocess":
                    _ov = options.get("_preproc_scale_override")
                    if _ov:
                        target_w, target_h = _ov
                # v8.51: convert video offsets to pixels if the user
                # selected fraction units. Frac is relative to the
                # canvas (target_w / target_h).
                _vo_units = str(options.get("video_offset_units",
                                             DEFAULT_VIDEO_OFFSET_UNITS)).lower()
                try:
                    _ox_f = float(ox) if ox not in (None, "") else 0.0
                except (TypeError, ValueError):
                    _ox_f = 0.0
                try:
                    _oy_f = float(oy) if oy not in (None, "") else 0.0
                except (TypeError, ValueError):
                    _oy_f = 0.0
                if _vo_units == "frac":
                    ox = int(round(_ox_f * target_w))
                    oy = int(round(_oy_f * target_h))
                else:
                    _res_scale = compute_resolution_scale_factor(target_w, target_h, options)
                    ox = int(round(_ox_f * _res_scale))
                    oy = int(round(_oy_f * _res_scale))
                safe_algo = ffmpeg_upscale_algo
                if not safe_algo:
                    raise VideoProcessingError("Upscale algorithm not specified in preset.")
                if use_cpu_scaling:
                    cpu_scale_flags = self._chroma_cpu_scale_flags(ffmpeg_upscale_algo)
                    scale_base = f"scale=w={target_w}:h={target_h}:flags={cpu_scale_flags}"
                    aspect_mode = options.get("aspect_mode", "pad")
                    if aspect_mode == 'pad':
                        pad_color = options.get("pad_color", DEFAULT_PAD_COLOR)
                        vf_filters.append(f"{scale_base}:force_original_aspect_ratio=decrease")
                        vf_filters.append(
                            f"pad={target_w}:{target_h}:({target_w}-iw)/2+{ox}:"
                            f"({target_h}-ih)/2+{oy}:{pad_color}")
                    elif aspect_mode == 'crop':
                        vf_filters.append(f"{scale_base}:force_original_aspect_ratio=increase")
                        vf_filters.append(f"crop={target_w}:{target_h}")
                    else:
                        vf_filters.append(scale_base)
                else:
                    scale_base = (f"scale_cuda=w={target_w}:h={target_h}:interp_algo={_normalize_cuda_interp_algo(safe_algo)}"
                                  f":format={cuda_work_fmt}")
                    apply_pixelate = options.get("aspect_pixelate", False)
                    apply_blur = options.get("aspect_blur", False)
                    apply_ambient = options.get("aspect_ambient", False)
                    has_bg_effect = apply_pixelate or apply_blur or apply_ambient
                    if has_bg_effect:
                        target_fmt = cuda_work_fmt
                        _bg_res_scale = compute_resolution_scale_factor(target_w, target_h, options)
                        fc_parts = []
                        if apply_pixelate or apply_blur:
                            fc_parts.append(f"{video_in_tag}split=2[v_bg_base][v_fg_in];")
                            bg_current = "[v_bg_base]"
                            v_fg_in_tag = "[v_fg_in]"
                        else:
                            bg_current = None
                            v_fg_in_tag = video_in_tag
                        if apply_pixelate:
                            mult = options.get("pixelate_multiplier", DEFAULT_PIXELATE_MULTIPLIER)
                            try:
                                m = max(1, int(mult))
                            except Exception:
                                m = 16
                            bright = options.get("pixelate_brightness", DEFAULT_PIXELATE_BRIGHTNESS)
                            sat = options.get("pixelate_saturation", DEFAULT_PIXELATE_SATURATION)
                            fc_parts.append(
                                f"{bg_current}scale_cuda=w={target_w // m}:h={target_h // m}:"
                                f"interp_algo={_normalize_cuda_interp_algo(safe_algo)}:format={target_fmt},")
                            fc_parts.append(
                                f"hwdownload,format={target_fmt},"
                                f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},"
                                f"eq=brightness={bright}:saturation={sat},hwupload_cuda,")
                            fc_parts.append(
                                f"scale_cuda=w={target_w}:h={target_h}:interp_algo=nearest:"
                                f"format={target_fmt}[v_bg_pixelated];")
                            bg_current = "[v_bg_pixelated]"
                        if apply_blur:
                            try:
                                sigma = round(float(options.get("blur_sigma", DEFAULT_BLUR_SIGMA)) * _bg_res_scale, 2)
                            except (TypeError, ValueError):
                                sigma = round(float(DEFAULT_BLUR_SIGMA) * _bg_res_scale, 2)
                            steps = options.get("blur_steps", DEFAULT_BLUR_STEPS)
                            bright = options.get("pixelate_brightness", DEFAULT_PIXELATE_BRIGHTNESS)
                            sat = options.get("pixelate_saturation", DEFAULT_PIXELATE_SATURATION)
                            _bg_engine = str(options.get("ambient_engine", DEFAULT_AMBIENT_ENGINE)).lower()
                            if _bg_engine == "cpu":
                                fc_parts.append(
                                    f"{bg_current}scale_cuda=w={target_w // 2}:h={target_h // 2}:"
                                    f"interp_algo={safe_algo}:format={target_fmt},")
                                fc_parts.append(
                                    f"hwdownload,format={target_fmt},"
                                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},"
                                    f"gblur=sigma={sigma}:steps={steps}")
                                if not apply_pixelate:
                                    fc_parts.append(f",eq=brightness={bright}:saturation={sat}")
                                fc_parts.append(f",format={target_fmt},hwupload_cuda,")
                                fc_parts.append(
                                    f"scale_cuda=w={target_w}:h={target_h}:interp_algo=bicubic:"
                                    f"format={target_fmt}[v_bg_blurred];")
                            else:
                                # v8.42 GPU AMBIENT ENGINE
                                _bg_small_w = max(2, target_w // 8)
                                _bg_small_h = max(2, target_h // 8)
                                fc_parts.append(
                                    f"{bg_current}scale_cuda=w={_bg_small_w}:h={_bg_small_h}:"
                                    f"interp_algo=bilinear:format={target_fmt},")
                                fc_parts.append(
                                    f"hwdownload,format={target_fmt},"
                                    f"setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,"
                                    f"eq=brightness={bright}:saturation={sat},"
                                    f"format={target_fmt},hwupload_cuda,")
                                fc_parts.append(
                                    f"scale_cuda=w={target_w}:h={target_h}:interp_algo=bicubic:"
                                    f"format={target_fmt}[v_bg_blurred];")
                            bg_current = "[v_bg_blurred]"
                        if apply_ambient:
                            try:
                                sigma = round(float(options.get("blur_sigma", "25")) * _bg_res_scale, 2)
                            except (TypeError, ValueError):
                                sigma = round(25.0 * _bg_res_scale, 2)
                            steps = options.get("blur_steps", "1")
                            sat = options.get("pixelate_saturation", "1.5")
                            spread_str = options.get("ambient_spread", DEFAULT_AMBIENT_SPREAD)
                            try:
                                spread = max(1, int(spread_str))
                            except Exception:
                                spread = 2
                            fc_parts.append(f"{v_fg_in_tag}split=2[v_fg_for_ambient][v_fg_in_real];")
                            fc_parts.append(
                                f"[v_fg_for_ambient]scale_cuda=w={target_w}:h={target_h}:"
                                f"interp_algo={_normalize_cuda_interp_algo(safe_algo)}:force_original_aspect_ratio=decrease:"
                                f"format={target_fmt},")
                            # pad_cuda only accepts 8-bit nv12/yuv420p surfaces, so a
                            # 10-bit p010le foreground (HDR output) makes it fail with
                            # "Unsupported input format". Do the pad on the CPU side
                            # instead — the ambient branch already round-trips through
                            # hwdownload/hwupload one step later for gblur, so this
                            # costs nothing extra.
                            fc_parts.append(
                                f"hwdownload,format={target_fmt},"
                                # v8.41 CHROMA-ALIGNMENT FIX: the aspect-preserving scale above
                                # lands on an odd height for a 16:9 source in a portrait canvas
                                # (2160x1215 in 2160x3840). The last 4:2:0 chroma row is then
                                # half-populated, and pad/blend/overlay carry that half-row
                                # into the output as an off-neutral chroma line at the seam
                                # with the black pad (visible as a green edge). One extra row
                                # of black here makes chroma well-formed for every downstream
                                # filter; invisible at display scale.
                                f"pad=ceil(iw/2)*2:ceil(ih/2)*2:(ow-iw)/2:(oh-ih)/2:black,"
                                f"pad={target_w}:{target_h}:"
                                f"(ow-iw)/2+{ox}:(oh-ih)/2+{oy}:black,"
                                f"format={target_fmt},hwupload_cuda,")
                            _ambient_engine = str(options.get("ambient_engine", DEFAULT_AMBIENT_ENGINE)).lower()
                            if _ambient_engine == "cpu":
                                fc_parts.append(
                                    f"scale_cuda=w={target_w // spread}:h={target_h // spread}:"
                                    f"interp_algo=bilinear:format={target_fmt},")
                                fc_parts.append(
                                    f"hwdownload,format={target_fmt},"
                                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},"
                                    f"gblur=sigma={sigma}:steps={steps},eq=saturation={sat},"
                                    f"format={target_fmt},hwupload_cuda,")
                                fc_parts.append(
                                    f"scale_cuda=w={target_w}:h={target_h}:interp_algo=bicubic:"
                                    f"format={target_fmt}[v_ambient_layer];")
                            else:
                                # v8.42 GPU AMBIENT ENGINE
                                _ambient_blur = max(4, spread * 4)
                                _amb_small_w = max(2, target_w // _ambient_blur)
                                _amb_small_h = max(2, target_h // _ambient_blur)
                                fc_parts.append(
                                    f"scale_cuda=w={_amb_small_w}:h={_amb_small_h}:"
                                    f"interp_algo=bilinear:format={target_fmt},")
                                fc_parts.append(
                                    f"hwdownload,format={target_fmt},"
                                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix},"
                                    f"eq=saturation={sat},"
                                    f"format={target_fmt},hwupload_cuda,")
                                fc_parts.append(
                                    f"scale_cuda=w={target_w}:h={target_h}:interp_algo=bicubic:"
                                    f"format={target_fmt}[v_ambient_layer];")
                            if apply_pixelate or apply_blur:
                                fc_parts.append(f"{bg_current}hwdownload,format={target_fmt}[v_bg_sys];")
                                fc_parts.append(
                                    f"[v_ambient_layer]hwdownload,format={target_fmt}[v_ambient_sys];")
                                # Keep the blend on CPU in 10-bit; the
                                # final overlay also happens on CPU.
                                fc_parts.append(
                                    f"[v_bg_sys][v_ambient_sys]blend=c0_mode=screen:"
                                    f"c1_mode=average:c2_mode=average[v_composited_bg];")
                                bg_current = "[v_composited_bg]"
                            else:
                                # Only ambient; download it and stay on CPU.
                                fc_parts.append(
                                    f"[v_ambient_layer]hwdownload,format={target_fmt}"
                                    f"[v_ambient_sys];")
                                bg_current = "[v_ambient_sys]"
                            # Foreground: scale on GPU, then download to CPU.
                            fc_parts.append(
                                f"[v_fg_in_real]scale_cuda=w={target_w}:h={target_h}:"
                                f"interp_algo={_normalize_cuda_interp_algo(safe_algo)}:force_original_aspect_ratio=decrease:"
                                # v8.41 CHROMA-ALIGNMENT FIX: normalize the odd-height
                                # aspect-preserving scale output to even dimensions before
                                # the overlay, so chroma is well-formed for the composite.
                                f"format={target_fmt},hwdownload,format={target_fmt},"
                                f"pad=ceil(iw/2)*2:ceil(ih/2)*2:(ow-iw)/2:(oh-ih)/2:black[v_fg_scaled];")
                        else:
                            # No ambient: has_bg_effect guarantees pixelate/blur,
                            # so bg_current is a GPU surface. Download it.
                            fc_parts.append(
                                f"{bg_current}hwdownload,format={target_fmt}[v_bg_sys];")
                            bg_current = "[v_bg_sys]"
                            fc_parts.append(
                                f"{v_fg_in_tag}scale_cuda=w={target_w}:h={target_h}:"
                                f"interp_algo={_normalize_cuda_interp_algo(safe_algo)}:force_original_aspect_ratio=decrease:"
                                # v8.41 CHROMA-ALIGNMENT FIX: normalize the odd-height
                                # aspect-preserving scale output to even dimensions before
                                # the overlay, so chroma is well-formed for the composite.
                                f"format={target_fmt},hwdownload,format={target_fmt},"
                                f"pad=ceil(iw/2)*2:ceil(ih/2)*2:(ow-iw)/2:(oh-ih)/2:black[v_fg_scaled];")
                        # overlay_cuda rejects p010le main/overlay inputs
                        # (10-bit HDR pipelines), and the p010le -> nv12
                        # fallback would silently drop to 8-bit. Do the
                        # composite on CPU in 10-bit, then upload once.
                        # Both inputs have already been hwdownload'd to
                        # {target_fmt} (p010le on CPU) by the branches above.
                        fc_parts.append(
                            f"{bg_current}[v_fg_scaled]overlay="
                            f"x=(W-w)/2+{ox}:y=(H-h)/2+{oy},"
                            f"setsar=1,format={target_fmt},hwupload_cuda[v_bg_combined]")
                        filter_complex_parts.append("".join(fc_parts))
                        video_in_tag = "[v_bg_combined]"
                    else:
                        aspect_mode = options.get("aspect_mode", "pad")
                        if aspect_mode == 'pad':
                            pad_color = options.get("pad_color", DEFAULT_PAD_COLOR)
                            vf_filters.append(f"{scale_base}:force_original_aspect_ratio=decrease")
                            if cuda_work_fmt == "p010le":
                                # pad_cuda does not support 10-bit p010le surfaces
                                cpu_filters.append(
                                    f"pad={target_w}:{target_h}:"
                                    f"floor(({target_w}-iw)/2+{ox}):floor(({target_h}-ih)/2+{oy}):"
                                    f"{pad_color}")
                            else:
                                vf_filters.append(
                                    f"pad_cuda={target_w}:{target_h}:"
                                    f"floor(({target_w}-iw)/2+{ox}):floor(({target_h}-ih)/2+{oy}):"
                                    f"{pad_color}")
                        elif aspect_mode == 'crop':
                            vf_filters.append(f"{scale_base}:force_original_aspect_ratio=increase")
                            cpu_filters.append(f"crop={target_w}:{target_h}")
                        else:
                            if (use_nvencc_resize and aspect_mode == "stretch"
                                    and not options.get("_preproc_scale_override")):
                                target_w, target_h = info["width"], info["height"]
                            else:
                                vf_filters.append(scale_base)
            if apply_hdr2sdr_lut:
                safe_lut = escape_ffmpeg_filter_path(options.get("lut_file", DEFAULT_LUT_PATH), base_dir=base_dir)
                cpu_filters.append(
                    f"scale=in_color_matrix=bt2020:out_color_matrix=bt709,format=rgb48le,"
                    f"lut3d=file={safe_lut}:interp=tetrahedral,"
                    f"scale=in_color_matrix=bt709:out_color_matrix=bt709,format={cuda_work_fmt},"
                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix}"
                )
            if options.get("fruc"):
                cpu_filters.append(f"minterpolate=fps={target_rate}")
            if options.get("use_sharpening"):
                algo = options.get("sharpening_algo")
                strength = options.get("sharpening_strength", "0.5")
                if algo == "cas":
                    cpu_filters.append(f"cas=strength={strength}")
                else:
                    cpu_filters.append(f"unsharp=luma_msize_x=3:luma_msize_y=3:luma_amount={strength}")
            if options.get("ffmpeg_denoise_vulkan"):
                cpu_filters.append(f"hwupload=vulkan,nlmeans_vulkan,hwdownload,format={cuda_work_fmt}")
            if info.get("is_interlaced"):
                cpu_filters.insert(0, "yadif=mode=send_frame:parity=auto:deint=all")
            if ass_burn_path:
                safe_ass = escape_ffmpeg_filter_path(ass_burn_path, base_dir=base_dir)
                cpu_filters.append(f"subtitles=filename={safe_ass}")
            if title_ass_path:
                safe_title_ass = escape_ffmpeg_filter_path(title_ass_path, base_dir=base_dir)
                cpu_filters.append(f"subtitles=filename={safe_title_ass}")
            # The preprocessor (encoder_backend == "preprocess") writes a
            # CPU-resident intermediate that a downstream encoder reads.
            # Leaving frames on a CUDA surface here forces FFmpeg to
            # auto-insert a scale (cuda -> yuv420p10le) that has no
            # hwdownload, producing "Impossible to convert between the
            # formats supported by the filter ...". Mirror the hybrid
            # path: terminate the graph on CPU frames when the backend
            # is the preprocessor or the encoder is CPU-software.
            # =====================================================
            # ROUND-TRIP DOCUMENTATION (DO NOT OPTIMIZE)
            # =====================================================
            # The pipeline for a non-hybrid NVENC job performs what
            # looks like a wasteful GPU -> CPU -> GPU round trip:
            #
            #     scale_cuda (CUDA surface, p010le on-device)
            #         |
            #         v   hwdownload,format=p010le
            #     CPU frames in p010le
            #         |
            #         v   format=yuv420p10le
            #     CPU frames in yuv420p10le
            #         |
            #         v   [FFmpeg sees encoder wants p010le, auto-inserts]
            #     auto_scale: yuv420p10le -> p010le  (CPU, same size)
            #         |
            #         v   hwupload_cuda (auto-inserted by wrapper)
            #     CUDA surface in p010le
            #         |
            #         v
            #     hevc_nvenc / av1_nvenc
            #
            # On a 3840x2880 10-bit 60p stream this costs roughly
            # 1.3 GB/s of PCIe traffic and one full-frame swscale
            # conversion per frame. It is NOT a bug and it is NOT
            # accidentally redundant.
            #
            # It exists because the encoder options in this function
            # declare a CPU pixel format via `-pix_fmt`:
            #
            #     encoder_opts = ["-c:v", "hevc_nvenc",
            #                     "-pix_fmt", "yuv420p10le", ...]
            #
            # When FFmpeg sees a filter graph that terminates on a
            # CUDA surface but an encoder that declares a CPU format,
            # it inserts an automatic swscale (`auto_scale`) between
            # them to bridge the two. swscale cannot read CUDA
            # surfaces, so it errors out with:
            #
            #     Impossible to convert between the formats supported
            #     by the filter 'Parsed_scale_cuda_0' and the filter
            #     'auto_scale_4'
            #     src: cuda
            #     dst: yuv420p yuyv422 rgb24 ... p010le ...
            #     Conversion failed!
            #
            # ...which kills the job before a single frame is
            # encoded. This was verified empirically (see the v8.54
            # patch history).
            #
            # Two ways out:
            #
            #   (a) Explicitly hwdownload the frames to CPU (this
            #       branch). The auto_scale step then succeeds
            #       because both sides are on the CPU. The NVENC
            #       wrapper re-uploads internally.
            #
            #   (b) Remove `-pix_fmt` from the encoder options AND
            #       terminate the filter graph on the CUDA surface.
            #       This requires FFmpeg to accept CUDA AVFrames
            #       directly for every NVENC codec variant we target
            #       and every FFmpeg version users might have. It is
            #       the "correct" fix but historically fragile:
            #       av1_nvenc's CUDA input path in particular has
            #       been inconsistent across FFmpeg releases.
            #
            # We choose (a) for robustness. A future contributor is
            # welcome to pursue (b), but only as one atomic change
            # with regression coverage across:
            #
            #   codecs:    h264 / hevc / av1 (all three NVENC)
            #   outputs:   SDR / HDR / Dolby Vision
            #   backends:  ffmpeg_only, nvencc_with_ffmpeg
            #   features:  subtitles, LUT, sharpening, DV ProRes
            #              composite, multi-stage superres, SDR-to-HDR
            #
            # Do not remove this hardcode casually. The cost of the
            # round trip (~15-30% on the preproc stage) is small
            # compared to the failure mode of a broken 8K job that
            # dies before frame 1.
            # =====================================================
            _leave_on_cpu = True
            _cuda_active = not _skip_cuda_upload
            if use_cpu_scaling:
                vf_filters.extend(cpu_filters)
                vf_filters.append(f"format={target_cpu_pix_fmt}")
            elif cpu_filters:
                processing_chain = []
                if _cuda_active:
                    processing_chain.append(f"hwdownload,format={cuda_work_fmt}")
                processing_chain.append(
                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix}")
                processing_chain.extend(cpu_filters)
                if _leave_on_cpu:
                    processing_chain.append(f"format={target_cpu_pix_fmt}")
                    vf_filters.append(",".join(processing_chain))
                else:
                    if not is_hdr_output:
                        processing_chain.append("format=nv12")
                    vf_filters.append(f"{','.join(processing_chain)},hwupload_cuda")
            elif _leave_on_cpu:
                # v8.36 HWDOWNLOAD FIX (extended): only hwdownload when the
                # frames are actually on a CUDA surface. When _cuda_active
                # is False, we came in on the decoder's native CPU format
                # and only need to normalise to the encoder's format.
                if _cuda_active:
                    vf_filters.append(f"hwdownload,format={cuda_work_fmt}")
                    if cuda_work_fmt != target_cpu_pix_fmt:
                        vf_filters.append(f"format={target_cpu_pix_fmt}")
                else:
                    vf_filters.append(f"format={target_cpu_pix_fmt}")
            if _leave_on_cpu and not vf_filters:
                # v8.36 HWDOWNLOAD FIX (extended): only hwdownload if the
                # frames are actually on a CUDA surface.
                if _cuda_active:
                    vf_filters.append(f"hwdownload,format={cuda_work_fmt}")
                if cuda_work_fmt != target_cpu_pix_fmt or not _cuda_active:
                    vf_filters.append(f"format={target_cpu_pix_fmt}")
            if vf_filters:
                filter_complex_parts.append(f"{video_in_tag}{','.join(vf_filters)}[v_out]")
                video_out_tag = "[v_out]"
            elif video_in_tag != cuda_video_in:
                video_out_tag = video_in_tag

        # Snap the composited picture to the job clock before concatenating a
        # blank tail. An explicit filter also handles the final held VFR frame.
        cfr_input = video_out_tag if video_out_tag.startswith("[") else f"[{video_out_tag}]"
        filter_complex_parts.append(f"{cfr_input}fps={target_rate}[v_cfr]")
        video_out_tag = "[v_cfr]"

        if options.get("add_blank_end", DEFAULT_ADD_BLANK_END):
            try:
                _blank_dur = float(options.get("blank_end_duration", DEFAULT_BLANK_END_DURATION))
            except (TypeError, ValueError):
                _blank_dur = 20.0
            if _blank_dur > 0:
                if 'target_w' not in locals() or target_w is None or 'target_h' not in locals() or target_h is None:
                    target_w, target_h = self.compute_target_resolution_for_options(options, info, orientation)
                _blank_v_src = (
                    f"color=c=black:s={target_w}x{target_h}:r={target_rate}:d={_blank_dur},"
                    f"format={target_cpu_pix_fmt},setsar=1,"
                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix}[v_blank_src]"
                )
                filter_complex_parts.append(_blank_v_src)
                filter_complex_parts.append(
                    f"{video_out_tag}format={target_cpu_pix_fmt},setsar=1,"
                    f"setparams=color_primaries={_cp_fix}:color_trc={_ct_fix}:colorspace={_cm_fix}:range={_r_fix}[v_main_base]"
                )
                filter_complex_parts.append("[v_main_base][v_blank_src]concat=n=2:v=1:a=0[v_out_blank]")
                video_out_tag = "[v_out_blank]"

                audio_fc_extra = []
                new_audio_cmd_parts = []
                idx = 0
                i = 0
                while i < len(audio_cmd_parts):
                    arg = audio_cmd_parts[i]
                    if arg == "-map" and i + 1 < len(audio_cmd_parts):
                        val = audio_cmd_parts[i + 1]
                        if val.startswith("[") and val.endswith("]"):
                            tag = val[1:-1]
                            if "51" in tag or "surround" in tag:
                                cl = "5.1(side)"
                            elif "center" in tag or "lfe" in tag or "mono" in tag:
                                cl = "mono"
                            else:
                                cl = "stereo"
                            blank_a_tag = f"a_blank_{idx}"
                            out_a_tag = f"{tag}_blank"
                            audio_fc_extra.append(
                                f"anullsrc=r=48000:cl={cl}:d={_blank_dur}[{blank_a_tag}];"
                                f"[{tag}][{blank_a_tag}]concat=n=2:v=0:a=1[{out_a_tag}]"
                            )
                            new_audio_cmd_parts.extend(["-map", f"[{out_a_tag}]"])
                            idx += 1
                            i += 2
                            continue
                        elif val.startswith("0:a"):
                            try:
                                streams = get_audio_stream_info(file_path)
                            except Exception:
                                streams = []
                            if streams:
                                for s_idx, s in enumerate(streams):
                                    src_ch = int(s.get("channels", 2))
                                    cl = "5.1(side)" if src_ch >= 6 else ("mono" if src_ch == 1 else "stereo")
                                    blank_a_tag = f"a_blank_{idx}"
                                    out_a_tag = f"a_pt_{idx}_blank"
                                    audio_fc_extra.append(
                                        f"[0:a:{s_idx}]asetpts=PTS-STARTPTS,aresample=48000[a_pt_{idx}];"
                                        f"anullsrc=r=48000:cl={cl}:d={_blank_dur}[{blank_a_tag}];"
                                        f"[a_pt_{idx}][{blank_a_tag}]concat=n=2:v=0:a=1[{out_a_tag}]"
                                    )
                                    new_audio_cmd_parts.extend(["-map", f"[{out_a_tag}]", f"-c:a:{s_idx}", "aac", f"-b:a:{s_idx}", "384k"])
                                    idx += 1
                                i += 2
                                while i < len(audio_cmd_parts):
                                    if audio_cmd_parts[i] == "-c:a" and i + 1 < len(audio_cmd_parts) and audio_cmd_parts[i+1] == "copy":
                                        i += 2
                                    elif audio_cmd_parts[i] == "copy":
                                        i += 1
                                    else:
                                        break
                                continue
                    new_audio_cmd_parts.append(arg)
                    i += 1
                audio_cmd_parts = new_audio_cmd_parts
                if audio_fc_extra:
                    if audio_fc_str:
                        audio_fc_str = audio_fc_str + ";" + ";".join(audio_fc_extra)
                    else:
                        audio_fc_str = ";".join(audio_fc_extra)

        eff_w, eff_h = ((target_w, target_h)
                        if ('target_w' in locals() and 'target_h' in locals()) else (None, None))
        if filter_complex_parts or audio_fc_str:
            full_fc = ";".join(filter(None, filter_complex_parts +
                                      ([audio_fc_str] if audio_fc_str else [])))
            cmd.extend(["-filter_complex", full_fc])
        cmd.extend(["-map", video_out_tag, "-r:v", target_rate, "-fps_mode:v", "cfr"])
        cmd.extend(audio_cmd_parts)
        bitrate_kbps, max_duration, input_duration = self.compute_target_bitrate_kbps(
            options, info, file_path)
        # v8.40 EXACT-DURATION PIN (FFmpeg muxer)
        # AAC adds a 1024-sample priming delay at the head of the stream
        # and pads the final AAC block up to the next 1024-sample boundary
        # with silence. FFmpeg's MP4 muxer normally trims both via an edit
        # list, but +negative_cts_offsets suppresses that list, so the
        # container's mvhd reports the padded length. At 48 kHz that's
        # +10.7 ms for a 3-minute source -- enough to push an exactly-
        # 180.000 s Short over YouTube's 180 s long-form threshold.
        #
        # Pin the container to the probed source duration with -t. For
        # chapter splits the seek window wins; a user-supplied
        # max_duration then caps that. -t is an output option, so the
        # muxer trims the AAC tail padding out of the reported duration.
        if seek_duration is not None:
            _pin_dur = float(seek_duration)
        elif input_duration and input_duration > 0:
            _pin_dur = float(input_duration)
            if max_duration > 0 and _pin_dur > float(max_duration):
                _pin_dur = float(max_duration)
        else:
            _pin_dur = 0.0
        if options.get("add_blank_end", DEFAULT_ADD_BLANK_END):
            try:
                _blank_dur_pin = float(options.get("blank_end_duration", DEFAULT_BLANK_END_DURATION))
            except (TypeError, ValueError):
                _blank_dur_pin = 20.0
            if _pin_dur > 0 and _blank_dur_pin > 0:
                _pin_dur += _blank_dur_pin
        if _pin_dur > 0:
            cmd.extend(["-t", f"{_pin_dur:.6f}"])
        gop_len = math.ceil(Fraction(target_rate) / 2)
        if encoder_backend == "preprocess":
            # Near-lossless intermediate (CQ 14). The preproc output is
            # re-encoded at least once downstream (twice when TrueHDR
            # runs), so bit-exact lossless buys nothing but ~20x disk
            # space. CQ 14 is visually indistinguishable from source and
            # leaves ample headroom for the AI/encoder passes that follow.
            _dv_prores_preproc = bool(options.get("_dv_prores_preproc", False))
            if _dv_prores_preproc:
                # v8.44 ProRes 422 LT composite: cm_analyze reads it directly
                # and NVEncC consumes it for the final encode.
                pix_fmt = "yuv422p10le"
                encoder_opts = ["-c:v", "prores_ks",
                                "-profile:v", "1",
                                "-pix_fmt", pix_fmt]
            elif is_hdr_output or _defer_lut_to_nvencc or info["bit_depth"] == 10:
                # v8.53 AV1-INTERMEDIATE OPTION
                # Match the intermediate codec to the final output
                # codec when that codec is AV1. HEVC otherwise.
                _job_codec = str(options.get("video_codec", "h264")).lower()
                if _job_codec == "av1":
                    pix_fmt = "p010le"
                    encoder_opts = ["-c:v", "av1_nvenc", "-pix_fmt", pix_fmt,
                                    "-preset", "p4", "-tune", "hq",
                                    "-rc", "vbr", "-cq", "14", "-b:v", "0"]
                else:
                    pix_fmt = "yuv420p10le"
                    encoder_opts = ["-c:v", "hevc_nvenc", "-pix_fmt", pix_fmt,
                                    "-preset", "p4", "-tune", "hq",
                                    "-rc", "vbr", "-cq", "14", "-b:v", "0"]
            else:
                pix_fmt = "yuv420p"
                encoder_opts = ["-c:v", "h264_nvenc", "-pix_fmt", pix_fmt,
                                "-preset", "p4", "-tune", "hq",
                                "-rc", "vbr", "-cq", "14", "-b:v", "0"]
            # The FFmpeg preprocessor only acts as the pre-TrueHDR stage
            # on the legacy inline path. When a TrueHDR preprocessor has
            # already run (v8.30), the input is HDR, so the output must
            # be tagged as HDR too.
            if (options.get("sdr_to_hdr", False)
                    and not options.get("_truehdr_preprocessed", False)):
                preproc_tags = {"primaries": "bt709", "trc": "bt709",
                                "matrix": "bt709", "range_ffmpeg": "tv"}
            else:
                preproc_tags = color_info
            encoder_opts.extend([
                "-color_primaries", preproc_tags["primaries"],
                "-color_trc", preproc_tags["trc"],
                "-colorspace", preproc_tags["matrix"],
                "-color_range", preproc_tags["range_ffmpeg"],
            ])
            cmd.extend(encoder_opts)
            # v8.35 NVENCC MKV + AUDIO-COPY FIX: matroska, not mp4
            # v8.44: DV ProRes composite uses MOV so cm_analyze accepts it.
            if _dv_prores_preproc:
                cmd.extend(["-f", "mov", output_file])
            else:
                cmd.extend(["-f", "matroska", output_file])
            return cmd
        selected_codec = options.get("video_codec", DEFAULT_VIDEO_CODEC)
        if is_cpu_encode:
            try:
                crf_val = float(options.get("cpu_crf", "0"))
            except ValueError:
                crf_val = 0.0
            if selected_codec == "h264":
                h264_pix = "yuv420p"
                h264_profile = self._chroma_h264_profile(chroma)
                if chroma == "422":
                    h264_pix = "yuv422p"
                elif chroma == "444":
                    h264_pix = "yuv444p"
                encoder_opts = ["-c:v", "libx264",
                                "-preset", options.get("cpu_x264_preset", DEFAULT_CPU_X264_PRESET),
                                "-profile:v", h264_profile, "-pix_fmt", h264_pix]
                if crf_val > 0:
                    encoder_opts.extend(["-crf", str(int(crf_val))])
                else:
                    encoder_opts.extend(["-b:v", f"{bitrate_kbps}k",
                                         "-maxrate", f"{bitrate_kbps * 2}k",
                                         "-bufsize", f"{bitrate_kbps * 2}k"])
            elif selected_codec == "hevc":
                hevc_pix = self._chroma_to_pix_fmt(chroma, 10 if is_hdr_output else 8)
                hevc_profile = self._chroma_hevc_profile(chroma, is_hdr_output)
                encoder_opts = ["-c:v", "libx265",
                                "-preset", options.get("cpu_x265_preset", DEFAULT_CPU_X265_PRESET),
                                "-profile:v", hevc_profile, "-pix_fmt", hevc_pix]
                if is_hdr_output:
                    md = options.get("hdr_master_display", DEFAULT_HDR_MASTER_DISPLAY)
                    cll = options.get("hdr_max_cll", DEFAULT_HDR_MAX_CLL)
                    x265_hdr_params = (
                        f"colorprim={color_info['primaries']}:transfer={color_info['trc']}:"
                        f"colormatrix={color_info['matrix']}:"
                        f"range={'limited' if color_info['range'] == 'tv' else 'full'}:"
                        f"hdr10=1:repeat-headers=1:master-display={md}:max-cll={cll}")
                    encoder_opts.extend(["-x265-params", x265_hdr_params])
                elif chroma != "420":
                    x265_params = (
                        f"colorprim={color_info['primaries']}:transfer={color_info['trc']}:"
                        f"colormatrix={color_info['matrix']}:"
                        f"range={'limited' if color_info['range'] == 'tv' else 'full'}")
                    encoder_opts.extend(["-x265-params", x265_params])
                if crf_val > 0:
                    encoder_opts.extend(["-crf", str(int(crf_val))])
                else:
                    encoder_opts.extend(["-b:v", f"{bitrate_kbps}k",
                                         "-maxrate", f"{bitrate_kbps * 2}k",
                                         "-bufsize", f"{bitrate_kbps * 2}k"])
            elif selected_codec == "av1":
                pix_fmt = "yuv420p10le"
                encoder_opts = ["-c:v", "libsvtav1",
                                "-preset", str(options.get("cpu_svtav1_preset",
                                                            DEFAULT_CPU_SVTAV1_PRESET)),
                                "-pix_fmt", pix_fmt]
                if is_hdr_output:
                    md = options.get("hdr_master_display", DEFAULT_HDR_MASTER_DISPLAY)
                    cll = options.get("hdr_max_cll", DEFAULT_HDR_MAX_CLL)
                    svt_hdr_params = (
                        f"color-primaries={color_info['svt_prim']}:"
                        f"transfer-characteristics={color_info['svt_trc']}:"
                        f"matrix-coefficients={color_info['svt_matrix']}:"
                        f"color-range={'0' if color_info['range'] == 'tv' else '1'}:"
                        f"mastering-display={md}:content-light={cll}")
                    encoder_opts.extend(["-svtav1-params", svt_hdr_params])
                else:
                    svt_params = (
                        f"color-primaries={color_info['svt_prim']}:"
                        f"transfer-characteristics={color_info['svt_trc']}:"
                        f"matrix-coefficients={color_info['svt_matrix']}:"
                        f"color-range={'0' if color_info['range'] == 'tv' else '1'}")
                    encoder_opts.extend(["-svtav1-params", svt_params])
                if crf_val > 0:
                    encoder_opts.extend(["-crf", str(int(crf_val))])
                else:
                    encoder_opts.extend(["-b:v", f"{bitrate_kbps}k",
                                         "-maxrate", f"{bitrate_kbps * 2}k",
                                         "-bufsize", f"{bitrate_kbps * 2}k"])
            else:
                raise VideoProcessingError(
                    f"Unsupported codec '{selected_codec}' for CPU software encoding")
            encoder_opts.extend(["-color_primaries", color_info["primaries"],
                                 "-color_trc", color_info["trc"],
                                 "-colorspace", color_info["matrix"],
                                 "-color_range", color_info["range_ffmpeg"]])
        else:
            nv_preset = options.get("nvenc_preset", DEFAULT_NVENC_PRESET)
            nv_tune = options.get("nvenc_tune", DEFAULT_NVENC_TUNE)
            nv_lookahead = options.get("nvenc_rc_lookahead", DEFAULT_NVENC_RC_LOOKAHEAD)
            nv_multipass = options.get("nvenc_multipass", DEFAULT_NVENC_MULTIPASS)
            nv_spatial_aq = options.get("nvenc_spatial_aq", DEFAULT_NVENC_SPATIAL_AQ)
            nv_temporal_aq = options.get("nvenc_temporal_aq", DEFAULT_NVENC_TEMPORAL_AQ)
            nv_bframes = options.get("nvenc_bframes", DEFAULT_NVENC_BFRAMES)
            nv_b_ref_mode = options.get("nvenc_b_ref_mode", DEFAULT_NVENC_B_REF_MODE)
            encoder_map = {"h264": "h264_nvenc", "hevc": "hevc_nvenc", "av1": "av1_nvenc"}
            encoder_name = encoder_map.get(selected_codec, "h264_nvenc")
            # h264_nvenc does not support tune=uhq (only hevc_nvenc / av1_nvenc do);
            # FFmpeg aborts with "Unable to parse 'tune' option value 'uhq'".
            if encoder_name == "h264_nvenc" and nv_tune == "uhq":
                print("[WARN] h264_nvenc does not support tune 'uhq'; falling back to 'hq'.")
                nv_tune = "hq"
            encoder_opts = ["-c:v", encoder_name, "-preset", nv_preset, "-tune", nv_tune]
            if selected_codec == "h264":
                nv_profile = options.get("nvenc_profile_sdr", DEFAULT_NVENC_PROFILE_SDR)
                encoder_opts.extend(["-profile:v", nv_profile])
            elif selected_codec == "hevc":
                if is_hdr_output:
                    nv_profile = options.get("nvenc_profile_hdr", DEFAULT_NVENC_PROFILE_HDR)
                else:
                    nv_profile = "main"
                encoder_opts.extend(["-profile:v", nv_profile])
            encoder_opts.extend(["-b:v", f"{bitrate_kbps}k",
                                 "-maxrate", f"{bitrate_kbps * 2}k",
                                 "-bufsize", f"{bitrate_kbps * 2}k",
                                 "-g", str(gop_len),
                                 "-bf", nv_bframes,
                                 "-b_ref_mode", nv_b_ref_mode,
                                 "-multipass", nv_multipass,
                                 "-spatial-aq", nv_spatial_aq,
                                 "-temporal-aq", nv_temporal_aq,
                                 "-rc-lookahead", nv_lookahead])
            encoder_opts.extend(["-color_primaries", color_info["primaries"],
                                 "-color_trc", color_info["trc"],
                                 "-colorspace", color_info["matrix"],
                                 "-color_range", color_info["range_ffmpeg"]])
            # PATCH1_VID_PY - FFmpeg's hevc_nvenc / av1_nvenc wrappers do not
            # expose -master_display / -max_cll / -max_fall as AVOptions.
            # Those are NVEncC-only flags (--master-display / --max-cll);
            # passing them here makes FFmpeg abort with:
            #     Unrecognized option 'master_display'.
            #     Error splitting the argument list: Option not found
            # The -color_primaries / -color_trc / -colorspace / -color_range
            # tags emitted above already signal BT.2020 + PQ to players. The
            # HDR10 ST 2086 / MaxCLL SEI side-metadata is simply omitted on
            # this FFmpeg-only NVENC path. NVEncC-backed jobs continue to
            # emit their own HDR10 SEI from construct_nvencc_command().
        if eff_w and eff_h:
            encoder_opts.extend(["-metadata:s:v", "rotate=0", "-aspect", f"{eff_w}:{eff_h}"])
        cmd.extend(encoder_opts)
        if audio_stream_groups:
            cmd.extend(audio_stream_groups)
        if str(output_file).lower().endswith(".mkv"):
            cmd.extend(["-f", "matroska", output_file])
        else:
            cmd.extend(["-movflags", "+faststart+negative_cts_offsets", "-f", "mp4", output_file])
        return cmd

    def validate_processing_settings(self):
        issues = []
        warnings = []
        if self.encoder_backend_var.get() in ["nvencc_with_ffmpeg", "nvencc_only",
                                              "nvencc_video_with_ffmpeg_audio"] and \
                not check_nvencc_availability():
            issues.append(f"NVEncC not found. Set NVENCC_PATH or ensure '{NVENCC_CMD}' is in PATH.")
        if self.output_format_var.get() == 'sdr':
            if self.hdr_to_sdr_lut_var.get():
                lut_path = self.lut_file_var.get()
                if not lut_path or not os.path.exists(lut_path):
                    issues.append(f"HDR-to-SDR LUT file not found: '{lut_path}'")
        if self.output_format_var.get() == 'hdr':
            if self.hdr_embed_lut_var.get():
                hdr_lut = self.hdr_lut_file_var.get()
                if not hdr_lut or not os.path.exists(hdr_lut):
                    issues.append(f"HDR embed LUT file not found: '{hdr_lut}'")
                delivery_target = DELIVERY_TARGET_LOOKUP.get(
                    self.audio_delivery_target_var.get(), DEFAULT_DELIVERY_TARGET)
                if delivery_target == "youtube_stereo_eclipsa":
                    issues.append(
                        "Embedding a .cube LUT requires an MKV container, which is incompatible "
                        "with IAMF/Eclipsa delivery (MP4 only). Disable LUT embedding or choose another audio target.")
        selected_codec = self.video_codec_var.get()
        if self.output_format_var.get() == "hdr" and selected_codec == "h264":
            issues.append("HDR output requires HEVC or AV1. H.264 cannot carry HDR.")
        if self.output_format_var.get() == "dolby_vision":
            cm_ok, dv_ok = check_dolby_tools()
            if not cm_ok:
                issues.append(
                    f"'{CM_ANALYZE_CMD}' not found. Required for Dolby Vision output.")
            if not dv_ok:
                issues.append(
                    f"'{DOVI_TOOL_CMD}' not found. Required for Dolby Vision output.")
            if self.video_codec_var.get() != "hevc":
                issues.append("Dolby Vision requires HEVC. Codec will be forced.")
            if self._get_effective_chroma() != "420":
                issues.append("Dolby Vision requires 4:2:0 chroma subsampling.")
            sel = self.job_listbox.curselection()
            if sel:
                try:
                    src_info = get_video_info(
                        self.processing_jobs[sel[0]]['video_path'])
                    if not src_info.get("is_hdr"):
                        if self.sdr_to_hdr_var.get():
                            pass
                        else:
                            warnings.append(
                                "Dolby Vision output on a non-HDR source will fail "
                                "in cm_analyze. Enable SDR-HDR conversion.")
                    _trc = str(src_info.get("color_transfer", "")).lower()
                    _ck = self.color_preset_hdr_var.get()
                    if _trc == "arib-std-b67" and _ck in ("dolby_vision_hlg",
                                                           "dolby_vision_auto"):
                        issues.append(
                            "cm_analyze cannot analyze HLG sources. Dolby Vision "
                            "Profile 8.4 is blocked.")
                    if (self.orientation_var.get() in ("hybrid (stacked)",
                                                          "hybrid-duo (dual source)")
                            and self.encoder_backend_var.get() == "ffmpeg_only"):
                        issues.append(
                            "Hybrid layouts + DV require an NVEncC backend.")
                    if self.processing_jobs[sel[0]]["options"].get(
                            "_duo_color_mismatch", False):
                        issues.append(
                            "Hybrid-duo inputs have mismatched color transfers.")
                    color_key = self.color_preset_hdr_var.get()
                    src_trc = src_info.get("color_transfer", "")
                    if color_key == "dolby_vision_auto":
                        if src_trc and src_trc not in ("smpte2084", "arib-std-b67"):
                            warnings.append(
                                f"DV auto-match: source transfer '{src_trc}' "
                                f"is not PQ or HLG. The pipeline will default "
                                f"to Profile 8.1 (PQ); cm_analyze may fail.")
                    else:
                        expected_trc = ("arib-std-b67"
                                        if color_key == "dolby_vision_hlg"
                                        else "smpte2084")
                        expected_label = ("HLG" if expected_trc == "arib-std-b67"
                                          else "PQ")
                        if src_trc and src_trc != expected_trc:
                            warnings.append(
                                f"Selected profile expects a {expected_label} source, "
                                f"but the input is {src_trc}. cm_analyze may fail or "
                                f"produce incorrect metadata.")
                except Exception:
                    pass
        if self.encoder_family_var.get() == "cpu_software":
            codec = self.video_codec_var.get()
            caps = check_ffmpeg_capabilities().get('cpu_codecs', {})
            req_encoder = {"h264": "libx264", "hevc": "libx265", "av1": "libsvtav1"}.get(codec)
            if req_encoder and not caps.get(req_encoder, False):
                issues.append(
                    f"Software encoder '{req_encoder}' is not supported by your current FFmpeg build.")
        chroma = self._get_effective_chroma()
        if chroma in ("422", "444") and self.output_format_var.get() == "hdr" and \
                selected_codec == "h264":
            issues.append("H.264 with 4:2:2/4:4:4 cannot carry HDR signaling. Choose HEVC or 4:2:0.")
        if chroma in ("422", "444") and self.orientation_var.get() in ("hybrid (stacked)",
                                                                       "hybrid-duo (dual source)"):
            issues.append(
                "4:2:2/4:4:4 chroma is not supported in Hybrid modes (GPU stacking is 4:2:0-only).")
        active_key = self._get_active_color_preset_key()
        active = COLOR_PRESET_LOOKUP.get(active_key, {})
        if active.get("mode") == "hdr" and self.output_format_var.get() != "hdr":
            issues.append("Selected Color Preset is HDR-only but Output Format is SDR.")
        if active.get("mode") == "sdr" and self.output_format_var.get() == "hdr":
            issues.append("Selected Color Preset is SDR-only but Output Format is HDR.")
        if active_key == "srgb" and self.output_format_var.get() == "hdr":
            issues.append("sRGB has no HDR variant. Choose BT.2020 PQ or HLG for HDR output.")
        if active_key in ("bt601_ntsc", "bt601_pal") and self.resolution_var.get() in \
                ("1080p", "2160p", "4320p"):
            warnings.append("BT.601 is intended for SD content. Use BT.709 for HD/UHD.")
        if selected_codec == "h264" and self.resolution_var.get() == "4320p":
            proceed = messagebox.askyesno(
                "H.264 + 4320p Warning",
                "H.264 with 4320p output is likely to fail on most NVENC GPUs.\n"
                "Do you want to continue anyway?")
            if not proceed:
                return False
        try:
            if not -70 <= float(self.loudness_target_var.get()) <= 0:
                issues.append("Loudness target must be between -70 and 0 LUFS.")
        except ValueError:
            issues.append("Invalid loudness target. Must be a number.")
        try:
            if int(self.ffmpeg_threads_var.get()) < 0:
                issues.append("FFmpeg threads must be 0 or a positive integer.")
        except ValueError:
            issues.append("FFmpeg threads must be an integer (0 = auto).")
        raw_priority = str(self.ffmpeg_priority_var.get()).strip().lower()
        if normalize_ffmpeg_priority(raw_priority) != raw_priority:
            issues.append(
                "FFmpeg priority must be one of: idle, below_normal, normal, above_normal, "
                "high, realtime.")
        target_code = DELIVERY_TARGET_LOOKUP.get(self.audio_delivery_target_var.get(), "custom")
        if target_code == "youtube_stereo_eclipsa":
            if self.encoder_backend_var.get() != "ffmpeg_only":
                issues.append(
                    "The Eclipsa (IAMF) delivery target requires the FFmpeg-only backend. "
                    "NVEncC cannot mux IAMF stream groups.")
            caps = check_ffmpeg_capabilities()
            if not caps.get("iamf", False):
                issues.append(
                    "The Eclipsa (IAMF) delivery target requires an FFmpeg build with the "
                    "'iamf' muxer. Your current FFmpeg appears to lack it.")
        # v8.34 SOFA PREFLIGHT
        # Per-job validation: figure out which enqueued jobs will
        # actually invoke Sofalizer, and require the SOFA file to
        # exist for each of them. The old check only looked at the
        # GUI field and only fired when the path was empty, so a
        # stale-but-nonempty path like
        #   E:\Small-Scripts\SOFALIZER\D1_48K_...sofa
        # would sail through validation and then hard-fail deep
        # inside _build_stereo_plus_51 during encoding.
        _sofa_auto_targets = {"youtube_stereo", "youtube_stereo_51",
                              "youtube_stereo_eclipsa"}
        for _job in self.processing_jobs:
            _jopts = _job.get("options", {})
            _jt = _jopts.get("audio_delivery_target", DEFAULT_DELIVERY_TARGET)
            _needs_sofa = False
            _why = ""
            if _jt in _sofa_auto_targets:
                try:
                    _streams = get_audio_stream_info(_job.get("video_path", ""))
                    _max_ch = max((int(s.get("channels", 0))
                                   for s in _streams), default=0)
                except Exception as _e:
                    _max_ch = 0
                    debug_print(f"Sofa preflight: probe failed for "
                                f"{_job.get('video_path', '?')}: {_e}")
                if _max_ch >= 6:
                    _needs_sofa = True
                    _why = (f"target '{_jt}' on a {_max_ch}-channel "
                            f"(surround) source")
            elif _jt == "custom":
                if _jopts.get("audio_stereo_sofalizer", False):
                    _needs_sofa = True
                    _why = "custom target with 'Stereo (Sofalizer)' enabled"
            if not _needs_sofa:
                continue
            _sp = (_jopts.get("sofa_file") or "").strip()
            _job_name = _job.get("display_name", "?")
            if not _sp:
                issues.append(
                    f"Job '{_job_name}' will use Sofalizer "
                    f"({_why}), but that job's SOFA file is not set.\n"
                    f"       Fix: set a SOFA file on the Audio tab "
                    f"(or select a different Delivery Target / "
                    f"uncheck Sofalizer), then re-apply to the job.")
            elif not os.path.exists(_sp):
                issues.append(
                    f"Job '{_job_name}' will use Sofalizer "
                    f"({_why}), but the SOFA file does not exist:\n"
                    f"       {_sp}\n"
                    f"       Fix: restore the file, point the Audio "
                    f"tab at an existing .sofa, or pick a different "
                    f"Delivery Target.")
        if target_code == "custom":
            if self.audio_stereo_sofalizer_var.get() and not self.audio_passthrough_var.get():
                sofa_path = self.sofa_file_var.get()
                if not sofa_path:
                    issues.append("Sofalizer audio is enabled, but no SOFA file has been selected.")
                elif not os.path.exists(sofa_path):
                    issues.append(f"The selected SOFA file does not exist: {sofa_path}")
            if not self.audio_passthrough_var.get():
                any_proc_selected = any([self.audio_mono_var.get(),
                                         self.audio_stereo_downmix_var.get(),
                                         self.audio_stereo_sofalizer_var.get(),
                                         self.audio_surround_51_var.get()])
                if not any_proc_selected:
                    issues.append(
                        "No audio processing tracks are selected. Choose at least one or "
                        "select Passthrough.")
        _s2h = self.sdr_to_hdr_var.get()
        _ofmt = self.output_format_var.get()
        _fam = self.encoder_family_var.get()
        _be = self.encoder_backend_var.get()
        _ck2 = self.color_preset_hdr_var.get()
        if _s2h:
            if _ofmt == "sdr":
                issues.append("SDR-HDR only applies to HDR or DV output.")
            if _fam != "nvenc" or _be not in ("nvencc_with_ffmpeg", "nvencc_only",
                                                "nvencc_video_with_ffmpeg_audio"):
                issues.append(
                    "SDR→HDR requires an NVEncC backend (NVIDIA GPU). "
                    "Switch to nvencc_only, nvencc_with_ffmpeg, or "
                    "nvencc_video_with_ffmpeg_audio.")
            if _ofmt == "hdr" and _ck2 == "bt2020_hlg":
                issues.append(
                    "TrueHDR produces PQ. HLG output not supported for SDR sources.")
        if (self.fruc_var.get()
                and self.output_format_var.get() == "dolby_vision"
                and self.orientation_var.get() in ("hybrid (stacked)",
                                                      "hybrid-duo (dual source)")):
            issues.append(
                "FRUC cannot be combined with Dolby Vision + hybrid layouts.")
        # Multi-stage upscaling (>2x ratios) is handled automatically via
        # the per-stage algorithms and the backend promotion in
        # _process_single_render_segment(). See
        # _resolve_multi_stage_config() for the chain decision.
        if warnings and not issues:
            messagebox.showwarning("Warnings", "\n".join(f"• {w}" for w in warnings))
        if issues:
            messagebox.showerror("Configuration Issues",
                                 "Please fix the following issues:\n" +
                                 "\n".join(f"• {issue}" for issue in issues))
            return False
        return True

    def test_render(self):
        if not self.processing_jobs:
            messagebox.showwarning("No Jobs", "Please add files to the queue.")
            return
        if not self.validate_processing_settings():
            return
        selected_indices = self.job_listbox.curselection()
        if selected_indices:
            jobs_to_test = [copy.deepcopy(self.processing_jobs[i]) for i in selected_indices]
        else:
            jobs_to_test = [copy.deepcopy(self.processing_jobs[0])]
        test_all_ch = bool(getattr(self, 'test_all_chapters_var', tk.BooleanVar(value=False)).get())
        test_ch_spec = (getattr(self, 'test_chapters_spec_var', tk.StringVar(value="")).get() or "").strip()
        for job in jobs_to_test:
            job['options']['seek_duration'] = 5.0
            job['options']['seek_start'] = 0.0
            job['options']['_is_test_render'] = True
            job['options']['_test_all_chapters'] = test_all_ch
            job['options']['_test_chapters_spec'] = test_ch_spec
            job['display_name'] = f"[TEST 5s] {job['display_name']}"
            job['options']['output_suffix_override'] = "_test"
        tracker = BatchTracker(jobs_to_test)
        tracker.start()
        self.output_mode = self.output_mode_var.get()
        self.start_button.config(state="disabled")
        if hasattr(self, 'test_button'):
            self.test_button.config(state="disabled")
        hibernate_flag = bool(self.hibernate_when_done_var.get())
        threading.Thread(target=self._process_files_thread,
                         args=(jobs_to_test, hibernate_flag, tracker), daemon=True).start()

    def start_processing(self):
        if not self.processing_jobs:
            messagebox.showwarning("No Jobs", "Please add files to the queue.")
            return
        if not self.validate_processing_settings():
            return
        self.output_mode = self.output_mode_var.get()
        hibernate_flag = bool(self.hibernate_when_done_var.get()) or any(
            j.get('options', {}).get('hibernate_when_done', False) for j in self.processing_jobs
        )
        close_gui = self.close_gui_var.get()
        if close_gui:
            jobs_snapshot = copy.deepcopy(self.processing_jobs)
            tracker = BatchTracker(jobs_snapshot)
            tracker.start()
            print("\n[INFO] 'Close GUI on Processing' enabled. Closing GUI and processing in console...")
            self.root.destroy()
            self._process_files_console(jobs_snapshot, hibernate_when_done=hibernate_flag, tracker=tracker)
            return
        self.start_button.config(state="disabled")
        if hasattr(self, 'test_button'):
            self.test_button.config(state="disabled")
        threading.Thread(target=self._process_files_thread,
                         args=(None, hibernate_flag, BatchTracker(self.processing_jobs).start()), daemon=True).start()

    def _trigger_system_hibernate(self):
        print("\n[INFO] Hibernate requested. Hibernating system...", flush=True)
        res = subprocess.run(["shutdown", "/h"], capture_output=True, text=True)
        if res.returncode != 0:
            err_detail = (res.stderr or res.stdout or "").strip()
            print(f"[WARN] 'shutdown /h' exited with code {res.returncode}"
                  + (f": {err_detail}" if err_detail else "")
                  + "; attempting PowrProf.SetSuspendState fallback...", flush=True)
            if sys.platform == "win32":
                try:
                    import ctypes
                    ctypes.windll.PowrProf.SetSuspendState(1, 0, 0)
                except Exception as e:
                    print(f"[ERROR] Hibernate fallback failed: {e}", flush=True)

    def _process_files_console(self, jobs, hibernate_when_done=False, tracker=None):
        if tracker is None:
            tracker = BatchTracker(jobs)
            tracker.start()
        global CURRENT_BATCH_TRACKER
        CURRENT_BATCH_TRACKER = tracker
        print("\n" + "=" * 80 + "\n--- Starting processing batch (Console Mode) ---")
        successful, failed = 0, 0
        total_jobs = len(jobs)
        try:
            for i, job in enumerate(jobs):
                tracker.job_started(i, job)
                print("\n" + "-" * 80 + f"\nStarting job {i + 1}/{total_jobs}: "
                      f"{job['display_name']}\n" + "-" * 80)
                try:
                    orientation = job['options'].get("orientation", DEFAULT_ORIENTATION)
                    resolution = job['options'].get("resolution", "Unknown")
                    print(f"[DEBUG] Job: {job['display_name']}")
                    print(f"[DEBUG] Orientation: {orientation}")
                    print(f"[DEBUG] Resolution: {resolution}")
                    output_file = self.build_ffmpeg_command_and_run(job, orientation)
                    successful += 1
                    tracker.job_succeeded(i, job, output_file=output_file, orientation=orientation)
                    print(f"[SUCCESS] Job '{job['display_name']}' completed successfully.")
                except KeyboardInterrupt:
                    raise
                except (VideoProcessingError, Exception) as e:
                    failed += 1
                    tracker.job_failed(i, job, error_msg=str(e), orientation=orientation)
                    print(f"\n[ERROR] Job failed for '{job['display_name']}': {e}")
            tracker.finish()
            tracker.print_summary()
        except KeyboardInterrupt:
            tracker.interrupt()
            tracker.print_summary()
            raise
        finally:
            CURRENT_BATCH_TRACKER = None
        final_message = f"Processing Complete in {tracker.get_total_duration_str()}: {successful} successful, {failed} failed"
        print("\n" + "=" * 80 + "\n" + final_message)
        hibernate = bool(hibernate_when_done) or any(
            j.get('options', {}).get('hibernate_when_done', False) for j in jobs
        )
        if hibernate:
            self._trigger_system_hibernate()
        sys.exit(0)

    def _process_files_thread(self, jobs_to_process=None, hibernate_when_done=False, tracker=None):
        if jobs_to_process is None:
            jobs_to_process = self.processing_jobs
        if tracker is None:
            tracker = BatchTracker(jobs_to_process)
            tracker.start()
        global CURRENT_BATCH_TRACKER
        CURRENT_BATCH_TRACKER = tracker
        print("\n" + "=" * 80 + "\n--- Starting processing batch ---")
        successful, failed = 0, 0
        total_jobs = len(jobs_to_process)
        try:
            for i, job in enumerate(jobs_to_process):
                tracker.job_started(i, job)
                self.root.after(0, lambda m=f"Processing {i + 1}/{total_jobs}: {job['display_name']}":
                                self.update_status(m))
                self.root.after(0, lambda: self.progress_bar.config(value=0))
                print("\n" + "-" * 80 + f"\nStarting job {i + 1}/{total_jobs}: "
                      f"{job['display_name']}\n" + "-" * 80)
                try:
                    orientation = job['options'].get("orientation", DEFAULT_ORIENTATION)
                    resolution = job['options'].get("resolution", "Unknown")
                    print(f"[DEBUG] Job: {job['display_name']}")
                    print(f"[DEBUG] Orientation: {orientation}")
                    print(f"[DEBUG] Resolution: {resolution}")
                    output_file = self.build_ffmpeg_command_and_run(job, orientation)
                    successful += 1
                    tracker.job_succeeded(i, job, output_file=output_file, orientation=orientation)
                    print(f"[SUCCESS] Job '{job['display_name']}' completed successfully.")
                except KeyboardInterrupt:
                    raise
                except (VideoProcessingError, Exception) as e:
                    failed += 1
                    tracker.job_failed(i, job, error_msg=str(e), orientation=orientation)
                    print(f"\n[ERROR] Job failed for '{job['display_name']}': {e}")
            tracker.finish()
            tracker.print_summary()
        except KeyboardInterrupt:
            tracker.interrupt()
            tracker.print_summary()
            raise
        finally:
            CURRENT_BATCH_TRACKER = None
        final_message = f"Processing Complete in {tracker.get_total_duration_str()}: {successful} successful, {failed} failed"
        print("\n" + "=" * 80 + "\n" + final_message)
        self.root.after(0, lambda: self.update_status(final_message))
        self.root.after(0, lambda: self.progress_bar.config(value=0))
        self.root.after(0, lambda: self.start_button.config(state="normal"))
        if hasattr(self, 'test_button'):
            self.root.after(0, lambda: self.test_button.config(state="normal"))
        hibernate = bool(hibernate_when_done) or any(
            j.get('options', {}).get('hibernate_when_done', False) for j in jobs_to_process
        )
        if hibernate:
            self._trigger_system_hibernate()

    def run_ffmpeg_command(self, cmd, duration=None, options=None, cwd=None):
        prepared_cmd = list(cmd)
        insert_flags = []
        ffmpeg_threads = normalize_ffmpeg_threads(
            (options or {}).get("ffmpeg_threads", DEFAULT_FFMPEG_THREADS))
        ffmpeg_priority = normalize_ffmpeg_priority(
            (options or {}).get("ffmpeg_priority", DEFAULT_FFMPEG_PRIORITY))
        if "-threads" not in prepared_cmd:
            insert_flags.extend(["-threads", str(ffmpeg_threads)])
        if "-loglevel" not in prepared_cmd:
            insert_flags.extend(["-loglevel", "verbose"])
        if "-stats" not in prepared_cmd and "-nostats" not in prepared_cmd:
            insert_flags.append("-stats")
        if "-stats_period" not in prepared_cmd:
            insert_flags.extend(["-stats_period", "0.5"])
        if insert_flags:
            prepared_cmd = [prepared_cmd[0]] + insert_flags + prepared_cmd[1:]
        print("Running FFmpeg command:")
        print(" ".join(f'"{c}"' if " " in c else c for c in prepared_cmd))
        print(f"[INFO] FFmpeg CPU settings: threads={ffmpeg_threads}, priority={ffmpeg_priority}")
        return safe_ffmpeg_execution(prepared_cmd, "video encoding", duration,
                                     self.update_progress, priority=ffmpeg_priority, cwd=cwd)

    def verify_output_file(self, file_path, options=None):
        print(f"--- Verifying output: {os.path.basename(file_path)} ---")
        try:
            cmd = [FFPROBE_CMD, "-v", "error", "-select_streams", "v:0", "-show_entries",
                   "stream=width,height,codec_name,pix_fmt,color_primaries,color_transfer,color_space,time_base,r_frame_rate",
                   "-of", "json", file_path]
            video_info = json.loads(safe_ffprobe(cmd, "output video verification").stdout)["streams"][0]
            rate = (options or {}).get("_cfr_rate") or video_info["r_frame_rate"]
            error = cadence_error(file_path, rate, video_info["time_base"])
            if error:
                raise VideoProcessingError(error)
            print(f"[VIDEO VER] Verified {rate} fps CFR")
            print(f"[VIDEO VER] {video_info.get('width')}x{video_info.get('height')} "
                  f"{video_info.get('codec_name')} {video_info.get('pix_fmt')}")
            print(f"[COLOR VER] primaries={video_info.get('color_primaries')} "
                  f"trc={video_info.get('color_transfer')} space={video_info.get('color_space')}")
            cmd_audio = [FFPROBE_CMD, "-v", "error", "-select_streams", "a", "-show_entries",
                         "stream=index,channels,channel_layout,codec_name:stream_tags=title",
                         "-of", "json", file_path]
            audio_info = json.loads(
                safe_ffprobe(cmd_audio, "output audio verification").stdout).get("streams", [])
            for s in audio_info:
                title = s.get('tags', {}).get('title', 'N/A')
                print(f"[AUDIO VER] Stream #{s.get('index')}: '{title}' "
                      f"({s.get('codec_name')}, {s.get('channels')} channels, "
                      f"'{s.get('channel_layout')}')")
            if options and _should_embed_hdr_lut(options):
                cmd_attach = [FFPROBE_CMD, "-v", "error", "-select_streams", "t", "-show_entries",
                              "stream=index,codec_name:stream_tags=filename,mimetype",
                              "-of", "json", file_path]
                attach_info = json.loads(
                    safe_ffprobe(cmd_attach, "output attachment verification").stdout).get("streams", [])
                cube_attached = False
                for att in attach_info:
                    tags = att.get('tags', {})
                    fn = tags.get('filename', '')
                    mime = tags.get('mimetype', '')
                    if mime == "application/x-cube" or fn.lower().endswith(".cube"):
                        cube_attached = True
                        print(f"[ATTACH VER] Embedded .cube LUT verified: '{fn}' (mime={mime})")
                if not cube_attached:
                    raise VideoProcessingError(
                        f"HDR output verification failed: application/x-cube attachment not found in {os.path.basename(file_path)}")
        except Exception as e:
            print(f"[ERROR] Verification failed: {e}")
            raise VideoProcessingError(f"Output verification failed for {os.path.basename(file_path)}: {e}")

    def measure_loudness(self, file_path, options=None):
        print(f"--- Measuring loudness: {os.path.basename(file_path)} ---")
        try:
            cmd = [FFMPEG_CMD, "-i", file_path, "-vn", "-sn", "-dn",
                   "-af", "loudnorm=print_format=json", "-f", "null", "-"]
            result = subprocess.run(cmd, capture_output=True, text=True, env=env)
            output = (result.stdout or "") + (result.stderr or "")
            json_match = re.search(r'\{[^{}]*"input_i"[^{}]*\}', output)
            if not json_match:
                json_match = re.search(r'\{[\s\S]*?"target_offset"[\s\S]*?\}', output)
            if json_match:
                raw_data = json.loads(json_match.group(0))
                measured_i = float(raw_data.get('input_i', 0))
                measured_tp = float(raw_data.get('input_tp', 0))
                measured_lra = float(raw_data.get('input_lra', 0))
                yt_target = -14.0
                diff = measured_i - yt_target
                enhanced_data = {
                    "__INFO__": "This JSON contains loudness data measured from the output file.",
                    "actual_integrated_loudness_lufs": f"{measured_i:.2f}",
                    "actual_true_peak_db": f"{measured_tp:.2f}",
                    "actual_loudness_range_lra": f"{measured_lra:.2f}",
                    "youtube_target_lufs": f"{yt_target:.1f}",
                    "status_vs_youtube": (f"{abs(diff):.2f}dB "
                                          f"{'louder' if diff > 0 else 'quieter'} than YouTube standard"),
                    "raw_ffmpeg_output": raw_data,
                }
                json_path = f"{file_path}.loudness.json"
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(enhanced_data, f, indent=4)
                print(f"[SUCCESS] Enhanced loudness report saved to: {os.path.basename(json_path)}")
                print(f"          Integrated: {measured_i:.2f} LUFS | "
                      f"Status: {enhanced_data['status_vs_youtube']}")
            else:
                print("[WARN] Could not find JSON loudness data in FFmpeg output.")
        except Exception as e:
            print(f"[ERROR] Loudness measurement failed: {e}")

    def add_files(self):
        ext_pattern = ";".join(f"*{ext}" for ext in sorted(SUPPORTED_VIDEO_EXTS))
        files = filedialog.askopenfilenames(
            filetypes=[("Video Files", ext_pattern),
                       ("All Files", "*.*")])
        if files:
            self.process_added_files(files)

    def handle_file_drop(self, event):
        files = self.root.tk.splitlist(event.data)
        if files:
            self.process_added_files(files)

    def remove_selected(self):
        for index in reversed(list(self.job_listbox.curselection())):
            del self.processing_jobs[index]
            self.job_listbox.delete(index)

    def clear_all(self):
        self.processing_jobs.clear()
        self.job_listbox.delete(0, tk.END)

    def select_all_files(self):
        self.job_listbox.select_set(0, tk.END)
        self.on_job_select(None)

    def clear_file_selection(self):
        self.job_listbox.select_clear(0, tk.END)
        self.on_job_select(None)

    def select_all_no_sub(self):
        self.job_listbox.selection_clear(0, tk.END)
        for i, job in enumerate(self.processing_jobs):
            if job.get('subtitle_path') is None:
                self.job_listbox.selection_set(i)
        self.on_job_select(None)

    def select_all_subbed(self):
        self.job_listbox.selection_clear(0, tk.END)
        for i, job in enumerate(self.processing_jobs):
            if job.get('subtitle_path') is not None:
                self.job_listbox.selection_set(i)
        self.on_job_select(None)

    def select_jobs_by_current_preset(self):
        target_preset = self.current_preset_var.get()
        if not target_preset:
            return
        self.job_listbox.selection_clear(0, tk.END)
        count = 0
        for i, job in enumerate(self.processing_jobs):
            if job.get('preset_name') == target_preset:
                self.job_listbox.selection_set(i)
                count += 1
        self.on_job_select(None)
        if count:
            self.update_status(f"Selected {count} jobs with preset '{target_preset}'")
        else:
            self.update_status(f"No jobs found with preset '{target_preset}'")

    @staticmethod
    def _natural_sort_key(text):
        """Case-insensitive natural sort key so 'ep2' sorts before 'ep10'."""
        return [(0, int(part), "") if part.isdigit() else (1, 0, part.casefold())
                for part in re.split(r"(\d+)", text or "") if part != ""]

    def _is_processing_active(self):
        btn = getattr(self, "start_button", None)
        try:
            return btn is not None and str(btn.cget("state")) == "disabled"
        except tk.TclError:
            return False

    def sort_jobs(self, key):
        """Sort the processing job queue by 'name', 'preset', 'subtitle', or 'language'.
        Clicking the same key again toggles ascending/descending."""
        if not self.processing_jobs:
            return
        if self._is_processing_active():
            self.update_status("Cannot sort jobs while processing is running.")
            return
        if self._job_sort_key == key:
            self._job_sort_desc = not self._job_sort_desc
        else:
            self._job_sort_key, self._job_sort_desc = key, False

        selected_ids = {id(self.processing_jobs[i]) for i in self.job_listbox.curselection()}

        def name_key(job):
            return self._natural_sort_key(os.path.basename(job.get("video_path") or ""))

        def preset_key(job):
            return self._natural_sort_key(job.get("preset_name") or "")

        def has_sub_key(job):
            return 0 if job.get("subtitle_path") else 1

        def sub_tag_key(job):
            return self._natural_sort_key(job.get("display_tag") or "")

        def lang_key(job):
            lang = self._get_language_subfolder_name(job)
            if lang:
                return (0, self._natural_sort_key(lang))
            return (1, self._natural_sort_key(job.get("display_tag") or ""))

        if key == "name":
            sort_fn = lambda j: (name_key(j), preset_key(j), has_sub_key(j), sub_tag_key(j))
        elif key == "preset":
            sort_fn = lambda j: (preset_key(j), name_key(j), has_sub_key(j), sub_tag_key(j))
        elif key == "language":
            sort_fn = lambda j: (lang_key(j), name_key(j), preset_key(j), has_sub_key(j), sub_tag_key(j))
        else:
            sort_fn = lambda j: (has_sub_key(j), name_key(j), preset_key(j), sub_tag_key(j))

        # In-place so existing references to self.processing_jobs stay valid.
        self.processing_jobs.sort(key=sort_fn, reverse=self._job_sort_desc)
        self._refresh_job_listbox(selected_ids)
        self._update_sort_button_labels()
        direction = "descending" if self._job_sort_desc else "ascending"
        self.update_status(f"Sorted {len(self.processing_jobs)} jobs by {key} ({direction})")

    def _refresh_job_listbox(self, selected_ids=None):
        selected_ids = selected_ids or set()
        self.job_listbox.delete(0, tk.END)
        first_sel = None
        for i, job in enumerate(self.processing_jobs):
            self.job_listbox.insert(tk.END, job.get("display_name", ""))
            if id(job) in selected_ids:
                self.job_listbox.selection_set(i)
                if first_sel is None:
                    first_sel = i
        if first_sel is not None:
            self.job_listbox.activate(first_sel)
            self.job_listbox.see(first_sel)
            self.on_job_select(None)

    def _update_sort_button_labels(self):
        arrow = " \u25bc" if self._job_sort_desc else " \u25b2"
        if hasattr(self, "sort_name_button"):
            self.sort_name_button.config(
                text="Name" + (arrow if self._job_sort_key == "name" else ""))
        if hasattr(self, "sort_preset_button"):
            self.sort_preset_button.config(
                text="Preset" + (arrow if self._job_sort_key == "preset" else ""))
        if hasattr(self, "sort_sub_button"):
            self.sort_sub_button.config(
                text="Subtitle" + (arrow if self._job_sort_key == "subtitle" else ""))
        if hasattr(self, "sort_lang_button"):
            self.sort_lang_button.config(
                text="Language" + (arrow if self._job_sort_key == "language" else ""))

    def invert_selection(self):
        selected_indices = self.job_listbox.curselection()
        for i in range(self.job_listbox.size()):
            if i in selected_indices:
                self.job_listbox.selection_clear(i)
            else:
                self.job_listbox.selection_set(i)
        self.on_job_select(None)

    def toggle_fruc_fps(self):
        self.fruc_fps_entry.config(state="normal" if self.fruc_var.get() else "disabled")


def disable_windows_console_quick_edit():
    """Disable Windows Console QuickEdit mode so stray mouse clicks don't pause batch encodes."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        h_stdin = kernel32.GetStdHandle(-10)
        if h_stdin and h_stdin != -1:
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(h_stdin, ctypes.byref(mode)):
                new_mode = (mode.value & ~0x0040) | 0x0080
                kernel32.SetConsoleMode(h_stdin, new_mode)
    except Exception:
        pass


if __name__ == "__main__":
    disable_windows_console_quick_edit()
    atexit.register(cleanup_tracked_temp_files)
    signal.signal(signal.SIGINT, handle_sigint)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, handle_sigint)

    parser = argparse.ArgumentParser(description="YouTube Batch Video Processing Tool",
                                     formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('-o', '--output-mode', dest='output_mode', choices=['local', 'pooled'],
                        default='local', help="Set initial output directory mode.")
    parser.add_argument('input_files', nargs='*',
                        help="Optional: Paths to video files or glob patterns.")
    parser.add_argument('-d', '--debug', action='store_true', help="Enable debug mode.")
    args = parser.parse_args()
    DEBUG_MODE = args.debug

    if not check_cuda_availability():
        messagebox.showerror("CUDA Not Available",
                             "CUDA hardware acceleration is not available or not detected in FFmpeg. "
                             "The application requires CUDA to run.\n"
                             "Please ensure your NVIDIA drivers are installed and you have a "
                             "compatible FFmpeg build.")
        sys.exit(1)

    capabilities = check_ffmpeg_capabilities()
    if not capabilities['nvenc']:
        messagebox.showwarning("NVENC Not Available",
                               "NVENC encoders not found in FFmpeg. Video encoding may fail.\n"
                               "Continuing anyway...")
    if not capabilities.get('iamf', False):
        print("[INFO] FFmpeg 'iamf' muxer not detected — Eclipsa target will be rejected at validation.")

    root = TkinterDnD.Tk()
    initial_files = []
    if args.input_files:
        for pattern in args.input_files:
            for matched_file in glob.glob(pattern):
                if os.path.splitext(matched_file)[1].lower() in SUPPORTED_VIDEO_EXTS:
                    initial_files.append(matched_file)
    else:
        print(f"[INFO] Scanning {os.getcwd()} and subdirectories...")
        for root_dir, _, filenames in os.walk(os.getcwd()):
            for filename in filenames:
                if os.path.splitext(filename)[1].lower() in SUPPORTED_VIDEO_EXTS:
                    initial_files.append(os.path.join(root_dir, filename))
        print(f"[INFO] Found {len(initial_files)} files.")

    app = VideoProcessorApp(root, sorted(list(set(initial_files))), args.output_mode)

    root.mainloop()
