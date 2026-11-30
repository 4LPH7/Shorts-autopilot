# Shorts Playbook (faceless, free, Claude writes, local render)

Researched 2026-11-30. Each rule carries a source and a confidence mark:

- **[P]** verified from a primary YouTube/Google source (Help Center, official doc, licence page).
- **[C]** creator, vendor or press claim. Treat as a heuristic to test, not a platform rule. Most vendor numbers are correlations, not experiments.

Measure every rule on your own channel in YouTube Studio (Viewed vs. swiped away, retention curve, engaged views). Third-party benchmarks disagree a lot.

---

## 1. Policy: what gets a channel demonetised or buried

| # | Rule | Mark | Source |
|---|------|------|--------|
| 1.1 | "Inauthentic content" (renamed from "repetitious", 15 Jul 2025) = content "that looks like it's made with a template", "minimal variation across videos", and "AI-generated content made with generic or unoriginal templates giving the impression of mass production". A same intro/outro is fine if the bulk differs. | [P] | https://support.google.com/youtube/answer/1311392 |
| 1.2 | Enforcement is **channel-wide**: monetization can be removed from the whole channel, not one video. YouTube says AI use itself is not banned; low-value mass production is. | [C] (press reporting YouTube statements) | https://www.socialmediatoday.com/news/youtube-clarifies-monetization-update-inauthentic-repeated-content/752892/ , https://www.searchenginejournal.com/youtube-clarifies-monetization-update-targeting-spam-not-reaction-channels/550123/ |
| 1.3 | "Reused content" not allowed: compilations "with little or no narrative", short videos "compiled from other social media websites", "readings of other materials you did not originally create". Allowed: clips with real commentary, critique, explanation. | [P] | https://support.google.com/youtube/answer/1311392 |
| 1.4 | Slideshows / "scrolling text with minimal or no narrative, commentary, or educational value" are not monetizable. Using AI to edit scripts or generate a unique background visual is allowed. | [P] | https://support.google.com/youtube/answer/1311392 |
| 1.5 | Oct 2026 Shorts recommendation update favours original content. Rene Ritchie: remixes need more than "VO descriptions of what's happening on screen, minor technical edits, or template-based bulk changes"; bring your own commentary, analysis and story. Affects reach, not monetization rules. | [C] (press report of a Creator Insider video, not watched directly) | https://www.searchenginejournal.com/youtube-original-shorts-reposted-clips-reach/591774/ , https://www.youtube.com/watch?v=XS2A6aExLaA |
| 1.6 | TTS / AI narration: neither the monetization policy page nor the disclosure page says TTS narration is banned or allowed. The risk is the template/no-added-value test in 1.1, not the voice itself. No primary source either way. | [P] (absence checked) | https://support.google.com/youtube/answer/1311392 , https://support.google.com/youtube/answer/14328491 |
| 1.7 | AI disclosure: needed for **realistic** synthetic or altered content (e.g. fake footage of a real place or event, a real person saying what they didn't). Not needed for AI-written scripts, titles, captions, idea generation, clearly unrealistic/animated content, or your own cloned voice. The label alone does not change recommendation or monetization. | [P] | https://support.google.com/youtube/answer/14328491 |
| 1.8 | Titles, thumbnails, descriptions must not mislead about what the video contains (spam / deceptive practices; malicious clickbait). Can lead to removal or loss of monetization. | [P] | https://support.google.com/youtube/answer/2801973 |
| 1.9 | YPP via Shorts: 1,000 subscribers + 10M public Shorts views in 90 days (expanded tier: 500 subs + 3M Shorts views). Private/unlisted views don't count. Press reports these thresholds are doubling; check the live page. | [P] / [C] for the change | https://support.google.com/youtube/answer/72851 , https://www.mediapost.com/publications/article/417147/youtube-doubles-eligibility-requirements-for-creator |

## 2. Format, length and music

| # | Rule | Mark | Source |
|---|------|------|--------|
| 2.1 | Shorts = vertical or square, up to 3 minutes (since 15 Oct 2024). | [P] | https://support.google.com/youtube/answer/15424877 |
| 2.2 | **A Short over 1 minute with any active Content ID claim is blocked globally** (no plays, no recommendations, no money). Shorts of 60 s or less are unaffected. YouTube Audio Library tracks get no Content ID claim. | [P] | https://support.google.com/youtube/answer/15424877 |
| 2.3 | Shorts Audio Library songs: most usable up to 90 s in a 3-minute Short, some only 30 or 60 s. | [P] | https://support.google.com/youtube/answer/15424877 |
| 2.4 | Average Shorts view duration fell to about 16 s in 2026 (from ~48 s), across 799,718 videos / 71,177 accounts. Plan for most viewers leaving before 20 s. | [C] (Metricool, n≈800k) | https://metricool.com/youtube-trends/ |
| 2.5 | 16–30 s had the best pooled median views (36,970) in 16,537 Shorts; but within-channel the edge is small (won on 57% of channels, ×1.09) and 121–180 s did best channel-balanced. Correlation only. Default 20–40 s; go longer only when the story holds. | [C] (OverseerOS) | https://www.overseeros.com/blog/best-youtube-shorts-length |
| 2.6 | 53% of 507 surveyed creators named under 30 s as best for views; 49% for shares. Survey, not measurement. | [C] (Adobe Express survey) | https://www.adobe.com/express/learn/blog/youtube-shorts-length-study |

## 3. Hook (first 1–3 s) and swipe-away

| # | Rule | Mark | Source |
|---|------|------|--------|
| 3.1 | "Viewed vs. swiped away" in Studio = % of times viewers watched vs. swiped past. This is the hook metric to optimise. YouTube does not publish its ranking weight. | [P] (definition) | https://support.google.com/youtube/answer/12220281 |
| 3.2 | Views now count when playback starts (Help page says all formats incl. Shorts; for Shorts since 31 Mar 2025, per press). Monetization and YPP still use **engaged views** (the old minimum-watch count). Compare old videos on engaged views. | [P] for current wording / [C] for date and monetization detail | https://support.google.com/youtube/answer/9313698 , https://techcrunch.com/2025/03/26/youtube-is-changing-how-youtube-shorts-views-are-counted |
| 3.3 | Speech in the first 3 s beat music-led openings: 10-second retention up ~25%; speech videos +5.6% engagement. **Facebook Reels data** (10,110 brand Reels), not YouTube. | [C] (Emplifi via Social Media Today) | https://www.socialmediatoday.com/news/human-speech-and-presence-help-drive-reels-engagement/815381 |
| 3.4 | Most drop-off happens in seconds 1–3; open on the claim or payoff, no intro, no greeting. Widely repeated, no published dataset. | [C] | https://www.opus.pro/blog/youtube-shorts-hook-formulas , https://vidiq.com/blog/post/viral-video-hooks-youtube-shorts/ |
| 3.5 | "Payoff preview": show the result first, then explain how. | [C] (vidIQ) | https://vidiq.com/blog/post/viral-video-hooks-youtube-shorts/ |

## 4. Pacing, captions, sound

| # | Rule | Mark | Source |
|---|------|------|--------|
| 4.1 | Pacing had minimal measured effect on retention (slight 30-s edge for slower videos). Cut on meaning, not on a timer. Facebook Reels data. | [C] (Emplifi) | https://emplifi.io/resources/facebook-reels-data/ |
| 4.2 | Narration 130–160 wpm for comprehension; above ~180 wpm causes fatigue. Unsourced vendor heuristic. | [C] | https://syllaby.io/blog/voiceover-pacing-silence-trimming-retention-editing/ |
| 4.3 | Most mobile video is watched sound-off (92% mobile, Verizon/Publicis). Meta found captions raise view time ~12% on average. One Verizon-linked study found no watch-time change but higher interaction. No Shorts-specific caption study found. Burn captions in. | [C] | https://www.3playmedia.com/blog/verizon-media-and-publicis-media-find-viewers-want-captions/ , https://www.3playmedia.com/blog/captions-increase-viewership-for-facebook-video-ads/ |
| 4.4 | Keep captions/text inside the safe area. YouTube's official **ad** safe-zone doc (vertical 1080×1920) keeps about 288 px top, 192 px right, 672 px bottom clear; conservative for organic Shorts. Creator consensus for organic: keep captions above ~300 px from the bottom and off the right button column. | [P] for ads doc / [C] for organic | https://services.google.com/fh/files/misc/universalsafezones-youtube.pdf , https://reap.video/blog/short-form-video-safe-zones |
| 4.5 | Background music showed no measurable effect on engagement or recall in a preregistered experiment (n=477, data videos). Music is seasoning, the voice carries the Short. | [C] (CHI 2026 paper, different content type) | https://openaccess.city.ac.uk/id/eprint/37604/1/3772318.3791466.pdf |

## 5. Loops and replays

| # | Rule | Mark | Source |
|---|------|------|--------|
| 5.1 | Shorts auto-replay, so average percentage viewed can exceed 100%; Shorts AVD is computed from engaged views and their watch time. | [P] (AVD basis) / [C] (>100%) | https://support.google.com/youtube/answer/9313698 , https://vidiq.com/blog/post/double-youtube-watch-time-looping-shorts |
| 5.2 | One channel's APV went from ~97% to ~187% after switching to looping Shorts. Single anecdote. | [C] (vidIQ) | https://vidiq.com/blog/post/double-youtube-watch-time-looping-shorts |
| 5.3 | Micro-length looping Reels (≤7 s): replays +18.7%, engagement +16.1%. Facebook data. | [C] (Emplifi) | https://www.socialmediatoday.com/news/human-speech-and-presence-help-drive-reels-engagement/815381 |
| 5.4 | A loop can inflate APV without real interest; judge loops by engaged views and subscribers, not APV alone. | [C] | https://faceless.so/blog/youtube-shorts-analytics-a-complete-guide |

## 6. Titles, descriptions, hashtags

| # | Rule | Mark | Source |
|---|------|------|--------|
| 6.1 | More than 60 hashtags on a video = **all** hashtags ignored. Hashtags must relate directly to the video; misleading ones can get it removed. No spaces. Up to 3 description hashtags show by the title. | [P] | https://support.google.com/youtube/answer/6390658 |
| 6.2 | Repetitive descriptive tags or sentences in the description are prohibited. | [P] | https://support.google.com/youtube/answer/6390658 |
| 6.3 | Shorts with hashtags: ~10% fewer views, ~9% more engagement; use 1–5 relevant ones. | [C] (Metricool) | https://metricool.com/youtube-trends/ |
| 6.4 | Title max 100 chars; keep under ~70 so it isn't cut; topic keyword early. | [C] | https://vidiq.com/blog/post/youtube-shorts-titles/ |

## 7. Cadence

| # | Rule | Mark | Source |
|---|------|------|--------|
| 7.1 | Pick a schedule you can keep; "consistency is key". | [P] | https://support.google.com/youtube/answer/12921536 |
| 7.2 | Per-post Shorts performance peaks at 2–4 uploads/week; total monthly views keep rising with volume. 35+ Shorts/month dragged long-form back to no-Shorts levels. | [C] (Metricool) | https://metricool.com/youtube-trends/ |
| 7.3 | New channels: median Short ~1,300 views at 30 days and flat across the first 10; best of first 10 is ~6.5× the first. More uploads = more tries at an outlier (interpretation, not causal). | [C] (vidIQ, 448k channels) | https://vidiq.com/research/youtube-first-10-videos-study/ |
| 7.4 | Saturday/Friday and 6–8 pm reported best by surveyed creators. Weak; use your own Studio "when your viewers are on YouTube". | [C] (Adobe survey) | https://www.adobe.com/express/learn/blog/youtube-shorts-length-study |

## 8. Stock footage licences

| # | Rule | Mark | Source |
|---|------|------|--------|
| 8.1 | Pixabay: free, no attribution, modifying allowed. Not allowed: redistributing clips unchanged, recognisable brands/logos used commercially, recognisable people in immoral/illegal/misleading use. | [P] | https://pixabay.com/service/license-summary/ |
| 8.2 | Pexels: free, no attribution. Not allowed: identifiable people shown in a bad light, implying endorsement by people or brands, reselling unaltered copies. | [P] | https://www.pexels.com/license/ |

---

## Rules to put in the script prompts

Each is checkable by code after Claude returns the script.

1. **Word count from length target.** `words = round(target_seconds × 2.5)` ±10% (≈150 wpm, [C] 4.2). Default target 25–40 s, so 60–100 words. Reject outside the band.
2. **First sentence ≤ 12 words and states the claim, number or payoff.** Reject if it starts with a greeting or contains "in this video", "today we", "let's talk", "did you know" without a following fact (3.3, 3.4).
3. **Narration starts at word 1, 0.0 s.** No silent or music-only lead-in in the timing plan (3.3).
4. **At least one concrete number, name or date** in the first two sentences (payoff preview, 3.5).
5. **At least one sentence of the script's own analysis**, a "why it matters" or "what this means" line that does not describe the picture. Reject scripts where every sentence is a literal description of visuals (1.4, 1.5).
6. **No sentence longer than 18 words**; every sentence can stand as one caption beat (4.3).
7. **Last sentence links back to the first** (shares a keyword or completes the opening line) so the replay reads as continuous (5.1). Never end with "subscribe", "like", "follow for more".
8. **Every factual claim is true and non-sensational.** Prompt Claude to output a `claims` list; reject any claim it marks uncertain (1.8).
9. **Title ≤ 70 chars, literally describes the content**, no ALL CAPS words beyond one, no promise the script doesn't deliver (1.8, 6.4).
10. **1–3 hashtags, each a topic word from the script**, plus optional `#shorts`. Total ≤ 5 (6.1, 6.3).
11. **Description: 1–2 plain sentences**, no tag lists, no repeated phrases (6.2).
12. **Variation guard:** the new script's opening 5 words and its structure label (e.g. "myth-bust", "countdown", "story", "how-it-works") must differ from the last 5 videos on the channel (1.1).

## Rules for the stock-footage maker

1. **1080×1920, 30 fps; captions and on-screen text above y=1620 (≥300 px from bottom) and clear of the right 192 px** (4.4).
2. **Voice starts at 0.0 s.** Music never opens alone; music sits at least 12 dB under the voice (3.3, 4.5).
3. **One clip per spoken beat, chosen from that beat's words**; no clip used twice in a video and no clip reused from the last 20 videos (1.1, 1.3, 1.5).
4. **Every clip is transformed**: cropped/reframed to 9:16, colour-graded, with motion and captions over it; never a raw clip played as-is (8.1, 8.2).
5. **≤ 60 s unless every music track is from YouTube's Audio Library** (Content ID block over 1 minute, 2.2). Default music: none or Audio Library.
6. **Reject clips with visible logos, brand names or identifiable faces** where the narration is negative (8.1, 8.2).
7. **Vary the look per video**: rotate caption style, grade and transition set so two consecutive Shorts don't share the same template (1.1).
8. **Last 1–2 s cut back to a frame that matches the first shot** so the loop is seamless (5.1, 5.2).
