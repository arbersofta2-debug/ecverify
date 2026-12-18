# ecverify distribution kit

Drafts only. Nothing here is scheduled, posted or sent. Wait until the release branch is merged, the public validation page is live, the Pages playground loads, and the intended package version can actually be installed. Check the channel's current rules before sharing. Disclose that you maintain the project.

**Links after the launch gate:** [repository](https://github.com/arbersofta2-debug/ecverify) · [public validation](https://github.com/arbersofta2-debug/ecverify/blob/main/docs/VALIDATION.md) · [educational playground](https://arbersofta2-debug.github.io/ecverify/) · [PyPI](https://pypi.org/project/ecverify/). The JavaScript playground is a separate educational implementation, not Python running in the browser.

**Evidence to reuse:** Two selected first-generation Eurocode 2 worked examples from the European Commission JRC, covering beam shear/stirrups and interior-column punching, yielded five numerical comparisons; all differ by less than 0.22% from the published rounded values. This is not validation of the whole Eurocode, a project, or every National Annex.

## 1. r/StructuralEngineering: peer critique

Check the [community rules](https://www.reddit.com/r/StructuralEngineering/about/rules/) and ask moderators if tool feedback is not clearly allowed. Use the format they permit; do not repost if removed.

**Title:** What would you check next in an open Eurocode 2 calculation trace?

> I maintain ecverify, a small open-source Python package for selected Eurocode checks. I reproduced two worked examples from the JRC (beam shear and stirrups, and punching at an interior column). Five reported values were within 0.22% of the published values as rounded. The validation page gives the numbers, source pages and assumptions.
>
> I’m looking for one independently sourced example that would give a tougher review of the implemented assumptions. Would you target a transition around a governing limit or start with a different check? I’m especially interested in what the trace should disclose so another engineer can reproduce it. This is a narrow verification tool, not a replacement for engineering review.
>
> Validation: https://github.com/arbersofta2-debug/ecverify/blob/main/docs/VALIDATION.md

## 2. r/CivilEngineering: report review conventions

**Hold unless the moderators explicitly approve**: [moderators have removed self-promotion](https://www.reddit.com/r/civilengineering/comments/1sfu16e/removed/). Don’t turn a no-promotion venue into a link-free workaround. If they do not approve, skip this channel and reuse the question in conversations where people opted in.

**Title:** What do you look for first when reviewing a calculation sheet?

> I maintain an open-source tool that produces printable HTML calculation sheets with inline SVG diagrams for supported examples. The trace identifies inputs, units, factors and the governing result. A Python helper can also run the same check with two National Annex factor sets and return both traces.
>
> When you receive somebody else’s sheet, which omission slows down your review most: the edition and Annex, the exact input values, the governing limit, or something else? I’m refining the report rather than asking for a design decision. If the moderators allow a link, I’ll attach the project’s sample report.

## 3. r/Python: personal-project showcase

Use Showoff Sunday **only if** a current thread or posting rule permits it; otherwise use the approved showcase format and required flair. See the [community rules](https://www.reddit.com/r/Python/about/rules/). Don't assume a Sunday time slot grants permission.

**Title:** ecverify: zero-runtime-dependency Python calculation traces

> I’m building ecverify, an MIT-licensed Python package that makes selected Eurocode checks inspectable. A check returns a structured result and the calculation steps, which can become a printable HTML sheet, including an inline SVG interaction diagram for a supported concrete column check. No runtime dependencies.
>
> I added a helper that runs an existing check with the same inputs and two selected National Annex factor sets, without duplicating the underlying formula. I’d welcome critique from Python users: does returning two normal result objects make the API easy enough to test and compose?
>
> Code and runnable examples: https://github.com/arbersofta2-debug/ecverify

## 4. Hacker News: Show HN, author writes it

Use the [Show HN rules](https://news.ycombinator.com/showhn.html) and [HN submission/comment guidelines](https://news.ycombinator.com/newsguidelines.html). HN asks authors to write their own titles and comments, without generated or AI-edited text. This is an outline for Arber to write personally, not text to paste. Skip if it would simply announce a minor upgrade to a previously submitted project, or if the account cannot submit; [HN has announced restrictions](https://news.ycombinator.com/showlim).

- **Title ingredients:** required Show HN prefix; project name; zero-runtime-dependency Python with inspectable Eurocode calculation traces. Lead with what people can try, not with the release number.
- **Link:** public repository if the quick start is live, or the no-sign-up educational playground if its release version is live. Note that the JS demo is separate from the Python engine.
- **Technical first comment outline:** why tracing a hand calculation mattered to you; one runnable repository example; how the result object carries the factors and produces HTML/SVG; two JRC cases and exactly what they do not prove; one specific design question about reproducibility or the API. Be present to discuss. Do not solicit votes or comments.

## 5. LinkedIn: European engineering audience

> What makes a calculation easy for another engineer to review?
>
> I built ecverify to keep the inputs, units, factors and result together for selected Eurocode checks. It’s MIT-licensed and runs in Python with no runtime dependencies. The images show a generated calculation sheet and the separate browser demo.
>
> For two published JRC Eurocode 2 examples, the five values I compared were all within 0.22% of the rounded published results. I’ve documented the inputs and the limits. This is not a claim of full Eurocode or national compliance.
>
> If you work with European National Annexes, what is one independently worked check you would want to see reproduced next?

Attach the real [calculation sheet](../assets/calc-sheet-preview.png) first and the [playground](../assets/playground-preview.png) second. Suggested alt text: “Printable calculation sheet with the axial force–moment interaction diagram” and “Educational browser playground with example inputs and a calculation result.” Check the crop in the composer; add the repository or validation link in a comment if the image post composer suppresses link previews. See [LinkedIn’s photo guidance](https://www.linkedin.com/help/linkedin/answer/a527229/share-photos-or-videos?lang=en).

## 6. Personal note: university or engineering peers

Send individually only where there is an existing relationship or an invitation. Choose the peer’s actual preset: `DE` (Germany), `UK` (United Kingdom), `IT` (Italy), or `FR` (France). The presets cover selected parameters only. No mailing list, attachment containing project data, or repeated follow-up.

> Hi [Name], I’m working on a small open-source Eurocode verification package. If you have 5–10 minutes, could you try one of the public examples with the [DE / UK / IT / FR] preset and tell me whether the trace makes it clear which factors were used and what is outside scope?
>
> The comparison example is in the README: https://github.com/arbersofta2-debug/ecverify. Please use public or fictional inputs only. An unclear line in the report, or one shareable worked-example reference, would help. No need to reply if you’re busy.

## Seven-day CET experiment

Use a Tuesday–Thursday start between **14:00 and 16:00 CET** only as a convenient reply window, not an optimal-time or GitHub Trending claim. The example starts Tuesday, with the observation window ending Monday. Shift around holidays or moderation decisions; do not compensate for a skip with duplicate posts.

| Day | Action |
| --- | --- |
| Tue | Check the release gate and public links; record a baseline. Share the image-led LinkedIn post if you can reply that afternoon. |
| Wed | Send a few relevant personal notes. Review civil/structural subreddit rules and seek approval if needed. |
| Thu | Choose **one** permitted discussion: structural engineering or a human-authored Show HN. Do not cross-post the same pitch. |
| Fri | Answer questions and fix reproduction blockers. Follow up on a Reddit draft only if it’s topical and explicitly permitted. |
| Sat | Turn useful feedback into issues or FAQ notes; avoid new promotion. |
| Sun | Use an explicitly permitted r/Python showcase if available; otherwise skip. |
| Mon | If another channel genuinely fits and you can stay to respond, choose it; otherwise close out. Record qualified feedback, reproducible reports, and opt-in contributions. |

At baseline and on Day 7, log public engagement and access-permitted GitHub traffic where available; note when attribution is unavailable. Record concrete feedback (a cited benchmark suggestion, a confirmed bug, or a contributor offer) separately from stars and impressions. Do not ask for votes, inflate numbers, claim causation, or promise trending or growth.
