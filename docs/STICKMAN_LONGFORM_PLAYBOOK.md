# Stickman long-form playbook (8-10 min, 16:9)

Research notes for the faceless psychology-of-persuasion channel: how to make an engaging 8-10 minute stick-figure explainer, and
how this repo should make one for free with a local pipeline (LLM fills a checked plan, Python compiles Stickman Kino `film.json` +
`scenes.js`, Kino voices and renders, master to Review). Researched 2026-11-30.

Marks: **[P]** primary source (YouTube Help/Blog, peer-reviewed paper, the tool's own docs, or a measurement in this repo).
**[C]** creator, vendor or press claim: a rule of thumb to test against our own retention graphs, not a law.

---

## 1. Hard limits from YouTube (read first)

- **Templated, mass-produced videos do not earn.** The YouTube Partner Program policy (renamed "inauthentic content" on 15 July 2025)
  excludes "similar or repetitive content with low educational value, commentary, narratives, or minimal variation across videos", and
  AI-generated content made from generic templates that looks mass-produced. A series is fine when each video has its own storyline,
  focus or concept, and a shared intro/outro is fine. [P] https://support.google.com/youtube/answer/1311392
  Press coverage of the July 2026 clarification adds that tutorials repeating material already common on the platform can fall in this
  category. [C] https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/
  **For us:** one fixed compiler is fine. Each film must still differ in its story, its central metaphor, its cold open and its cases.
  The outline checker enforces this (outline rule 9).
- **The title and thumbnail must be delivered.** The spam policy bans "titles, thumbnails or descriptions leading viewers to believe
  that they will see something in a video, but then not including it". [P] https://support.google.com/youtube/answer/2801973
- **Disclosure.** Only realistic altered or synthetic content needs the "altered content" flag. Unrealistic animation does not, and a
  flat stick figure is clearly not realistic. A synthetic voice that imitates a real person would need the flag. Kokoro's stock voices
  do not imitate anyone. [P] https://support.google.com/youtube/answer/14328491
- **Mid-rolls need at least 8:00**, counted on the whole upload. YouTube's systems pick breaks, and manual slots are allowed too.
  Slots at "a pause in audio or transition in visual" are more likely to serve ads. Slots mid-sentence or mid-action are less likely.
  [P] https://support.google.com/youtube/answer/6175006 ·
  Since May 2025 YouTube has favoured natural break points. [P] https://blog.youtube/creator-and-artist-stories/mid-roll-ads-updates-explained/
  **For us:** target 8:30-9:45 in total so a short voice take can't drop the film under 8:00. Build a real pause at every chapter seam.
- **Chapters**: the first timestamp is 00:00, there are at least 3 timestamps in ascending order, and each chapter lasts at least 10 s.
  [P] https://support.google.com/youtube/answer/9884579
- **End screens** sit in the last 5-20 s of the video and hold up to 4 elements on 16:9. They must fit inside the video, so the closing
  seconds have to be built for them. [P] https://support.google.com/youtube/answer/6388789
- **Thumbnail**: 1280x720, at least 640 px wide. [P] https://support.google.com/youtube/answer/72431
  Test & Compare runs up to 3 titles, thumbnails or both, and picks the winner by **watch-time share**, not CTR.
  [P] https://support.google.com/youtube/answer/16391400

## 2. The first 30 seconds

- YouTube's "Intro" metric is the share of viewers still watching at 0:30. Its advice: make the first 30 s match what the title and
  thumbnail promised, and test styles. [P] https://support.google.com/youtube/answer/9314415
- Confirm the click in about the first 7 s (show what the title promised), add a second hook by about 15 s, and tell viewers what they
  are waiting for (Nick DiGiovanni, via a Colin and Samir episode transcript). [C] https://thetranscriptdesk.substack.com/p/the-youtube-playbook-in-37-minutes
- Open on an action or a result, never a greeting. [C] https://vidiq.com/blog/post/audience-retention-secrets-youtube/
- If the best moments come late in the video, move strong content earlier, because the audience shrinks over the length of a video.
  [P] https://support.google.com/youtube/answer/9314415
- **For us:** cold open first (a concrete case + the surprising true number + the central question), and only then the 3-4 s Kino
  title sting. No channel name, no "in this video", no subscribe request.

## 3. Shape of 8-10 minutes: chapters, open loops, re-hooks

- **Segment it.** Engagement on 6.9M edX sessions fell for longer videos. The authors advise chunks under ~6 min, and found
  Khan-style hand drawing more engaging than slides. [P] https://www.doi.org/10.1145/2556325.2566239
  Mayer's **segmenting** principle says long narrated animations work better in chunks; **signaling** says to mark the organisation
  of the material. [P] https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf
  **For us:** 5-7 chapters of 60-120 s, each one mechanism, each marked by an on-screen chapter card (signaling without narration).
- **Open loops work through curiosity, not Zeigarnik.** Curiosity comes from a felt *information gap* (Loewenstein 1994, extended in
  Golman & Loewenstein). [P] https://www.cmu.edu/dietrich/sds/docs/golman/golman_loewenstein_curiosity.pdf
  High-curiosity states improved memory even for incidental material shown while waiting for the answer. [P] https://pmc.ncbi.nlm.nih.gov/articles/PMC4252494
  The popular "unfinished tasks are remembered better" (Zeigarnik) claim failed a 2025 meta-analysis: no memory advantage, only a
  tendency to resume. [P] https://ideas.repec.org/a/pal/palcom/v12y2025i1d10.1057_s41599-025-05000-w.html
  **For us:** pose a specific, answerable question (the viewer needs some prior knowledge for a gap to feel like a gap), delay the
  answer, then pay it off. One central question spans the film, and each chapter opens and closes its own smaller one. Never cite
  Zeigarnik on screen as settled science.
- **Hook, payoff, new hook.** Creators describe the structure as hook, build-up, reward, re-hook, build-up, payoff ("breadcrumbing").
  [C] https://vidiq.com/blog/post/audience-retention-secrets-youtube/
- **Midpoint re-engagement.** One storyline can't carry a long video, so add a side story or a new element around the middle
  (MrBeast's example: about 3:00 and 6:00). [C] https://thetranscriptdesk.substack.com/p/the-youtube-playbook-in-37-minutes
- **Read dips and spikes.** Dips are where viewers skip or leave, and spikes are rewatches. A spike can also mean the content was
  unclear. [P] https://support.google.com/youtube/answer/9314415
- **Benchmarks.** vidIQ's own long-form averaged 30.3% viewed, and they say no AVD is universally "good". [C] https://vidiq.com/blog/post/average-view-duration/
  AIR Media-Tech reports a median of about 30% APV for 5-15 min videos, with the top quarter above 41%. [C] https://air.io/en/youtube-hacks/watch-time-vs-average-view-duration

## 4. Pictures: visual change rate and motion graphics

- **Change cadence.** Creator advice ranges from every 2-4 s to every 5-7 s for shorts, and every 20-30 s for presenter-led long-form.
  The same sources warn that when everything flashes, nothing surprises. [C] https://faceless.so/blog/7-video-pattern-interrupts-that-boost-retention ·
  https://faceless.so/blog/9-tactics-to-increase-short-form-video-watch-time · https://mysocial.io/blog/en/youtube-presenter-led-videos
  Kino's director skill sets "a visible change every 2-3 s" (a pose, a prop, a camera move, a chart growing, a word highlighting),
  never idle for more than ~2 s, and one focal point at a time.
  [P] `D:/PROJECTS/_ext/stickman-kino/skills/stickman-director/SKILL.md` §4
  Film editing rhythms have trended toward varied shot lengths, which the authors read as an attention-holding pattern. That reading is
  disputed. [P] https://www.psychologicalscience.org/journals/psychological-science/0956797610361679/ · critique: https://cinemetrics.uchicago.edu/article/7026830d-73a7-4b27-b8fe-41ebe823589b
  **For us:** a small event every ≤3 s inside a clip (cheap: a pose, prop or text beat), a bigger change (layout, environment,
  chart) every clip of ~8-12 s, and the biggest change (transition + card + music shift) at chapter seams. Vary it: not a metronome.
- **Picture the words when they are said (temporal contiguity),** and put labels next to the thing they name (spatial contiguity).
  [P] Mayer (UNH PDF above). A label should appear on a chart line exactly when the narration mentions it. [C] https://faceless.so/blog/7-video-pattern-interrupts-that-boost-retention
- **Cut the extras (coherence).** Extraneous words, pictures and sounds hurt learning. A meta-analysis of 58 studies found
  "seductive details" lower learning outcomes. [P] Mayer (UNH PDF) · Moreno & Mayer 2000: https://tecfa.unige.ch/tecfa/teaching/methodo/Moreno_Mayer00.pdf
  · meta-analysis summary: https://news.wsu.edu/2020/03/19/seductive-details-inhibit-learning/
- **Redundancy.** On-screen text that repeats the narration verbatim tends to hurt, though the evidence is weak (d≈0.10). Keep screen
  text to short labels, not sentences. [P] Mayer (UNH PDF)
- **Concrete metaphors and physical action** over labels: a funnel that floods, a scale that tips. Keep semantic colour slots
  a1 problem, a2 answer, a3 reward. [P] Kino director SKILL §4. The engine has bar/line/pie charts, counters, flow, versus, timeline,
  funnel, balance, matrix, a camera (`push/pan/focus/whip/follow`), 15 transitions and environments.
  [P] `D:/PROJECTS/_ext/stickman-kino/docs/engine-api.md`

## 5. Narration pace

- Kokoro `am_michael` at speed 1.0 measured **2.4 words/s (144 wpm)** in this repo. [P] `stickman.py` `WPS`. Kino plans at ≈2.4 w/s.
  [P] Kino director SKILL §3
- Creator budgets: 125-150 wpm conversational [C] https://vidiq.com/blog/post/write-youtube-video-script/. A teaching guide cites
  185-254 wpm from MOOC engagement data. [C] https://oer.hax.psu.edu/bto108/sites/haxcellence/foster-student-engagement
  Guo et al. report that faster, enthusiastic speakers held engagement better. [P] DOI above (detail via summaries)
  **For us:** keep 2.4 w/s, which is safe for comprehension. Hold energy with short sentences and concrete nouns, not speed.
  A 9:00 film ≈ 8:30 of voiced content ≈ **1,150-1,300 words**.

## 6. Music and sound effects

- Background music is a "seductive detail" when it is unrelated to the content. Results are mixed: some studies find no effect,
  others harm. Instrumental music is less distracting than music with lyrics. [P] https://pmc.ncbi.nlm.nih.gov/articles/PMC5671572
- Under narration, sit music about 18-24 dB below the voice and duck it while speech plays. [C] https://www.overseeros.com/blog/background-music-volume-under-voiceover
- YouTube turns loud uploads down to roughly -14 LUFS and never turns quiet ones up. The figure is measured, not published by YouTube.
  [C] https://productionadvice.co.uk/youtube-loudness/
- Repo lesson (commit cc60fef): constant scribble or tick SFX beds were rejected as hiss. Sound goes only on seams, bars, a short count
  and the payoff. [P-local]
  **For us:** instrumental music only, ducked under VO, swelling slightly in VO-free seams and the end screen. SFX ≤1 per clip, only on
  a reveal, a seam or a payoff.

## 7. Packaging (titles and thumbnails)

- Packaging gets the leverage: creators spend most time on production, but the idea, title and thumbnail move views most (Paddy
  Galloway). [C] https://thetranscriptdesk.substack.com/p/the-youtube-playbook-in-37-minutes · https://www.colinandsamir.com/resources/the-new-rules-of-youtube-from-paddy-galloway
- Test up to 3 variants. The winner is judged on watch-time share, so a clickbait thumbnail that loses viewers at 0:30 loses the test.
  [P] https://support.google.com/youtube/answer/16391400
  **For us:** the pipeline writes 3 title variants + 3 thumbnail concepts into Review. A human uploads and runs the test. Nothing is
  published by the pipeline.

## 8. Channels in this style and how others produce them

- OverSimplified (stick figures over a blank screen with a voiceover, long-form history) is the reference stick-figure format.
  [C] https://podcastle.ai/blog/who-is-oversimplified. Psych2Go shows the psychology-explainer niche at scale (~13M subscribers).
  [C] https://socialblade.com/youtube/handle/psych2go/achievements
- Kurzgesagt's process: research-first scripts from books and papers, expert checks, a public sources sheet per video.
  [P] https://kurzgesagt.org/youtube/
- Free AI stickman workflows online are script-first: script, then voice, then visuals mapped to narration timestamps, then edit. Most
  use paid or cloud image/video generators for the visuals. [C] https://saturaai.com/blog/how-to-build-stickman-youtube-videos-with-free-ai-workflow-behind-81-000-view-chan-lcrn7- ·
  https://www.vidau.ai/stick-figure-animation-ai-with-claude-higgsfield/
- "Video as code" with Claude goes through Remotion or HyperFrames (HTML+GSAP rendered to video). [P] https://cdn.jsdelivr.net/gh/heygen-com/hyperframes@main/README.md ·
  [C] https://www.mindstudio.ai/blog/claude-code-video-editing-motion-graphics
  **Our edge:** no image generators at all. The free LLM fills a *checked plan* (words, cue words, prop names from Kino's catalogue,
  real numbers with sources), and deterministic Python compiles the animation. That gives per-film variety in substance with
  consistent craft, which is exactly what the inauthentic-content policy separates. The LLM never writes animation code, and every
  frame is a pure function of time.

## 9. Gap between today's code and long-form (closed)

The gap this section described is now built:
- `stick_templates.py` holds both layout sets: `LAYOUT["9:16"]` for Shorts and `LAYOUT["16:9"]` for long films (figure at 0.2W or
  0.8W, the visual region in the other two thirds, headline over the region).
- `stickman_long.py` outlines first (`check_outline`) and then writes one batch per chapter plus the cold open and the close
  (`check_chapter`, resumable), emitting the same per-scene template plans as the Shorts. It compiles 16:9 chunks per chapter, voices,
  checks, renders and joins them. The Long video page and `run_daily.bat --stickman-long` start it.
- **Word budget correction.** The 1,150-1,300 words in §5 and in rule 1 below assumed no overhead and would overrun 10:00. The built
  budget subtracts about 56 s of clip seams, chapter cards, the sting and the 20 s end screen from a 510-585 s total: about
  **1,090-1,270 words at speed 1.0** (about 1,200-1,400 at 1.1). `check_outline` enforces it.

---

## Rules for the long-form outline prompt

Each rule names a field or count that `check_plan`-style code can assert.

1. **Budget.** Total VO is 1,150-1,300 words at `WPS = 2.4`, so with the 4 s sting, chapter cards and a 20 s end screen the film lands
   at 8:30-9:45 (above the 8:00 mid-roll line). [P] 6175006, `stickman.py`
2. **Shape.** `cold_open` (55-75 words, ≤30 s) + 5-7 `chapters` (each 145-290 words ≈ 60-120 s, 5-12 scenes) + `close` (35-60 words).
   Each scene is 18-30 words and one idea. [P] Guo 2014, Mayer segmenting
3. **Promise.** `promise` = the title's key noun phrase. It appears in the first 2 VO sentences, and the cold open states the surprising
   true number or result the title promises. No greeting, channel name, "in this video", "today" or question as sentence 1.
   [P] 9314415, 2801973
4. **Open loops.** `central_question` is posed in the cold open and answered only in the last chapter. Each chapter has `question`
   (raised in its first scene) and `answer` (stated in its last scene), and its last sentence is a `tease` (≤15 words, a complete
   sentence) that leads into the next chapter's question. [P] Loewenstein/Golman, Gruber 2014
5. **Midpoint pivot.** The chapter covering 45-55% of the word budget opens on a new case, experiment or reversal not previewed in the
   cold open (`pivot: true` on exactly one chapter). [C] MrBeast via transcript
6. **Evidence.** One real mechanism per chapter, anchored in a concrete case (a named study, brand, price or experiment). Every number
   has `source` (author or organisation + year) or `illustrative: true`. A `chart` is allowed only for ≥2 sourced numbers.
   Contested findings (e.g. Zeigarnik memory, power posing) are never stated as settled. [P] Kurzgesagt process, 2025 meta-analysis
7. **No narrated structure.** VO never contains chapter, part one/two, section, hook, payoff, twist, mechanism, "in this video", "let's
   dive in", "subscribe". Chapter `title` (2-5 concrete words, e.g. "The $6.50 decoy") exists only on screen. [P-local] 428cd8a, `STRUCTURE`
8. **Sentences.** No sentence over 18 words. Each scene fills `visual` (one physical action + ≤3 catalogue props or one diagram) and
   cue words that occur in its own VO. [P] Kino director §3-4
9. **Material variation.** `engine` (Kino A-E), `open_type` (case story | number | experiment | everyday mistake), `metaphor` and
   chapter count: the (engine, open_type) pair must differ from each of the last 3 films, and `metaphor` from the last 10
   (checked against `stickman.used()`). [P] 1311392
10. **Close.** The last chapter answers `central_question`. The `close` calls back to the cold-open image or line and gives one
    takeaway. The only call to action is a "watch next" pointer in the close; no like/subscribe asks anywhere else. [P] Kino director §3; [C] retention advice
11. **Natural seams.** Every chapter ends on a complete sentence with its beat resolved (no sentence or action spanning a seam), so
    mid-roll slots and chapter cuts land on pauses. [P] 6175006
12. **Packaging.** `titles`: 3 variants ≤60 characters, each containing `promise`, none claiming anything the VO does not deliver.
    `thumbnails`: 3 concepts (≤4 words of text, one figure + one prop, one accent colour) for Test & Compare. [P] 16391400, 2801973

## Rules for the scene compiler

1. **16:9 layouts.** A fixed set of landscape layouts: figure in the left or right third, text in the clean third, action in the centre.
   No 9:16 coordinates. Consecutive clips never reuse the same layout or figure side. [P] Kino director §4
2. **Change ≤3 s.** In every clip, sort all timed events (pose, prop, mark, text, chart step, camera). The gap between consecutive
   events, and from the last event to the clip end, is ≤3.0 s. Assert it in `self_test`. [P] Kino director §4
3. **Contiguity.** Every prop, label, mark and chart step is timed with `cue_time` on the word that names it (±0.3 s), and each label
   sits next to its object. [P] Mayer temporal/spatial contiguity
4. **Text.** Each block is ≤6 words, with ≤2 blocks on screen. A headline is never a verbatim VO sentence. No burned-in captions on
   16:9; write an `.srt` from the VO instead. [P] Mayer redundancy, Kino director §4
5. **Chapter seams.** A 2-2.5 s chapter card (title only, no VO), a ≥1.0 s VO gap, the same transition type on both sides of the cut,
   and a music swell. Within a chapter use continuity cuts (end on the pose or direction the next clip opens on). [P] 6175006, Kino engine-api
6. **chapters.txt from real durations.** First line `00:00`, ≥3 entries, each ≥10 s, from the rendered clip lengths (not estimates).
   Also write manual mid-roll suggestions at seam pauses ≥60 s apart. [P] 9884579, 6175006
7. **Motion grammar.** Every move is eased, with durations ≥0.4 s. One slow camera `push` or `pan` per clip. `whip`/`shake` only at
   seams or on impacts. No `Math.random`/`Date`: every frame is a pure function of time. [P-local] Kino engine, hard rule
8. **Diagrams over decoration.** Each chapter has ≥1 diagram (flow, versus, funnel, balance, timeline, cycle, or a chart when the data
   is sourced numbers). Props must picture what the scene says; no decorative extras. [P] Mayer coherence, repo 428cd8a
9. **Audio.** Instrumental music, ducked about 20 dB under VO and swelling in VO-free seams and the end screen. ≤1 SFX per clip, only
   on a reveal, seam or payoff; no beds. Master to -14 LUFS integrated. [C] mix guides; [P-local] cc60fef
10. **End screen.** The final 20 s outro has no VO and no key information, leaving 4 tile zones clear. Fail the build if the total is
    <8:15 or >10:00. [P] 6388789, 6175006
