# Creation from scratch

## Route by the visual requirement

Code is well suited to typography, diagrams, abstract worlds, stylized characters, charts, and procedural effects. A coding agent does not automatically become a photorealistic video model. Use generated footage only through a supported authorized service. If none is available, choose a feasible procedural treatment or disclose the missing capability instead of relabeling a slideshow as photorealistic film.

## Concept before implementation

Write two or three one-sentence treatments internally, then choose the one that best serves the brief. Identify a visual metaphor, the information needed to understand it, and the emotional payoff. Give every beat a different job. Vary shot size, perspective, and density in service of the story.

A trailer can progress through intrigue → demonstration → evidence → reveal → held end card. A short visual story can progress through want → attempt → obstacle → changed approach → consequence. These are structures to adapt, not mandatory five-slide templates.

Use a single master schedule for picture, text, music, and effects. Work backward from the payoff so the buildup earns it. Define how long each message needs to be seen. Check text in a first-time mobile viewing, not only while scrubbing familiar content.

## Generated-shot continuity

Maintain a compact visual bible: subject identity, geometry/clothes, scale, setting, props, palette, lighting, lenses, and screen direction. Generate a representative difficult shot first. Use available reference-image/first-frame controls to preserve continuity. Inspect faces, hands, text, object permanence, motion physics, and end frames before paying for the remaining shots.

Create original shot prompts using: shot intent; subject; action; setting; camera/lens; lighting/material; duration; continuity anchors; and specific exclusions only where necessary. Do not bury a six-second action under a paragraph of contradictory camera commands. Keep editable titles/captions outside generative footage.

## Narrative 3D

Use a design sheet or explicit geometry specification. Preserve silhouette, proportions, colors, and articulation across shots. Lock a world coordinate system and scale. Define camera positions, focal targets, lighting, and contact shadows. Show the important object large enough to understand.

Stage action before decoration. Make intention readable through gaze, posture, weight, anticipation, and reaction. Distinguish action time from reaction time; a technically correct fast movement still needs a readable consequence. Make props contact hands/surfaces convincingly and avoid interpenetration. Favor controlled silhouettes over complex rigs with broken motion.

Represent animation as a function of scene time. For physics, bake/cache a fixed-step simulation and sample it, or use analytic trajectories. Never depend on real wall-clock time, variable render speed, or cumulative state in arbitrary-seek capture. Preserve shot continuity and object state explicitly at boundaries.

For Three.js, preload models/textures/fonts, set the camera aspect to the output size, render the scene at the requested timestamp, and wait for GPU/frame completion before capture. Test software rendering if hardware acceleration is unavailable. If using Remotion's ThreeCanvas, follow its frame-driven APIs; do not assume ordinary real-time useFrame animation will export correctly.

## Voice and facts

Estimate spoken duration, generate a scratch narration if authorized, and measure its actual length before final timing. Rewrite/retime the script instead of stretching speech to an unnatural speed. Check pronunciations and do not silently clone an identifiable voice.

For product films, use supplied or verified claims. Remove unsupported metrics, invented customers, and unavailable features. A placeholder mockup is an art direction tool, not factual proof. Keep source links in the production report.
