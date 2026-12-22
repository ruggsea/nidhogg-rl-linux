# Baseline + swords and fighter state

This is an offline observation module, not a change to the running learners. The first test after the four runs should use the better model and change only what it can see. Keep its nine actions, rewards, discount, opponent schedule and four-frame history. Keep room geometry for a later test.

## What the spare game showed

On 2026-12-22 the spare Castle game used display `:96` and its own Wine prefix under `artemis:~/nf-p/pau-sword/`. Normal keyboard inputs changed the poses. The reader sampled game records and captured the 320 by 200 window at a target of 15 Hz. It did not write game memory. The evidence is in `observations/<sequence>/frames.jsonl` and the corresponding numbered PNG files. Frame numbers below start at zero. Labels describe what is visible, not what the input was supposed to do.

Each record is 0x200 bytes. Type, instance ID and sprite are unsigned 32-bit values at +0xB8, +0xB4 and +0xBC. Coordinates are 32-bit floats at +0xEC and +0xF0. Resolve the two fighter types from the match binding. Do not infer the player from the type, colour from the address, or a child object from a fixed distance in memory.

| Field | Object type and offset | Evidence and limits |
| --- | --- | --- |
| Standing guard | For fighter 155 use hand 154; for 244 use hand 243. Hand ID = fighter ID + 2. Subtract hand Y from fighter Y. Body type 74, ID + 1, sprite +0xBC. | High = 25 px and body 461, middle = 19 and 465, low = 12 and 463. In `guard01` yellow shows all three at 15, 5 and 48; orange at 75, 59 and 48. The white blade appears at screen rows 144-145, 151 and 158-159. Do not infer guard from height during a jump or wind-up. |
| Held or bare | Hand sprite +0xBC = 580 or 21 respectively. | `throw02` orange hand changes at frame 16, `throw03` yellow at 33. The hand object stays near its owner when bare. A distance check alone would be wrong. `throw01` is an armed thrust, not a throw. |
| Flying blade | 153 or 242, sprite 211, world X/Y. | `throw02` 24 shows the leftward throw and `throw03` 40 shows the rightward throw. The other fighter crouches below the blade. |
| Disarmed blade | 65, sprite 211, moving X/Y. | `parry05` 15 shows two weapons. The yellow hand record changes at 18 during a white flash. Frame 19 shows separation, and at 24 a separate blade is above the fighters. The same type can appear on impact after a throw, so this means a moving loose blade, not proof of a parry. |
| Ground blade | 167, sprite 580, world X/Y. | `parry05` 63 shows a blade at the floor left of the orange fighter, X=917, Y=191. Duplicate objects can coexist briefly on landing. |
| Velocity estimate | Fighter 155/244: X minus float +0xFC and Y minus float +0x100. | `parry03` 18 gives X steps +2 and -2. `guard01` 79 and `throw02` 64 show upward motion; `throw02` 73 shows downward motion. These are displacements per game update, not pixels per second. Ignore jumps over 8 px in either component. |
| Posture | Body 74, sprite +0xBC: 255 low, 344/299 airborne, 301 falling, 297 down after death. | `guard01` 33 and `throw02` 30 show crouching; `guard01` 79 shows a jump; `fight01` 45 shows the fallen fighter. Do not equate 297 with a temporary knockdown. |
| Attack | Body sprite 356 with a bare hand; 441 or 445 with a held sword. | `throw02` 48 and `throw03` 68 show punches. `throw01` 31 shows an armed thrust. These labels do not cover every possible attack. |

## Observation layout

`code_pau/tools/sword_obs.py` keeps the original ten numbers first. `extend` adds six values for the learner and six for the opponent: guard, held, horizontal motion, vertical motion, posture and strike. Guard is -1/0/+1 for low/middle/high and -2 when unavailable. Held is +1 for armed, -1 for bare and 0 for unknown. Motion is divided by eight. Posture is -2 for dead, -1 for crouching, +1 for airborne and 0 otherwise. Strike is +1 for punch, -1 for sword thrust and 0 otherwise. The last three values give one loose blade's relative X/400, Y/200 and kind (+1 flying, +0.5 dropped, -1 floor, 0 absent). Prefer the nearest flying sword, then the nearest moving drop, then the nearest floor pickup. Other loose blades are omitted. Both horizontal motions and the blade displacement use the learner's attack direction.

`expand` copies the old ten input weights separately in each of four frames. The new input rows start at zero. The target starts equal to the expanded online model. The optimizer starts empty. Do not load old replay into an expanded buffer. Old opponents still need ten inputs. No new observation has been sent to an active learner.

## Reproduction

Run `PYTHONPATH=code_pau .venv/bin/python -B -m unittest tools.sword_obs_test` for the recorded samples and the model conversion. Run `PYTHONPATH=code_pau .venv/bin/python -B -m tools.sword_clip_check <observations>` on a copy of the spare recordings. The second check verifies frame order, the saved samples and the white blade rows in the six standing poses. Only those six poses have an automated image check. Other pictured examples were inspected visually.

Open work before training: verify guard bindings after respawn and room changes, locate moving loose objects without large reads per step, measure the 15 Hz budget, and connect the larger observation to replay and opponents. Rolling, nonfatal knockdown, climbing, respawn wait and invulnerability have no reliable independent labels yet. Missing records are not proof of any of those states.
