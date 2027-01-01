# Giant robot sandworm

A giant robot sandworm that roams the dunes of octavus. **The model is finished and works in the engine. The code that makes it
move hasn't been started, and that is the job described here.**

![The worm](previews/2_worm.png)

## The idea

- A huge armoured machine, about 570 units long and 50 across. A player is about 20 tall.
- It wanders the open sand by itself as part of the map, like the janitor does. It belongs to no team.
- Its body snakes along behind the head, following the path the head took.
- Later it dives under the sand, bursts out, opens its three jaws and swallows players whole.

Build it in two stages, so there is something to see early.

### Stage 1: it roams

- It travels around octavus in wide curves, staying outdoors on the sand and rising and falling with the dunes.
- The body follows smoothly, with no gaps at the joints.
- It has its own colours, and looks the same to everyone in the match.
- It can be shot anywhere along its body, and blocks players who walk into it.
- It can be killed, and comes back after a while.
- It doesn't attack or burrow yet.

**Done when** it roams octavus for 10 minutes without entering a building, getting stuck or opening a joint, a second client sees the
same worm, and it returns after being killed.

### Stage 2: it hunts

- **Burrowing:** dives and surfaces, with dust and a rumble as a warning.
- **Attacking:** picks a target, opens its jaws, lunges and bites.
- **Swallowing:** whoever is in the mouth when it shuts is gone, with an obituary of its own.
- **Sounds:** moving, jaws, bite, hurt and death. None exist yet.

### Not decided yet

| Question | Suggestion |
|---|---|
| Can it be killed in stage 1? | Yes, with high health and a long respawn |
| Does touching it hurt? | Not until stage 2 |
| How does it know where it can go? | Anywhere with open sky and enough room, with a roaming radius on its entity if it strays |
| How does it die? | Explosions along the body, with the pieces thrown as debris. There is no death animation |
| What happens in instagib? | Keep its normal health, or one shot kills it |

## What's ready

- **Three models**, in `data/unixfreak/models/sandworm/`: `head`, `body` and `tail`. A worm is one head, any number of bodies
  (10 in the previews) and one tail. They share one set of textures, and each has two LODs.
- **Head animations:** idle, open and bite.
- **Four separate colours:** armour, accents, small lights and eyes.
- **A test script**, `test.cfg`, to see it in game now.
- **Previews**, in `previews/`: [pieces](previews/1_pieces.png), [joint](previews/3_joint.png), [mouth](previews/4_mouth.png),
  [colours](previews/6_colours.png), [jaws moving](previews/8_jaws.gif), [in octavus](previews/11_octavus_wormhere.png).

### Get the files

The models and this folder are on two branches of a fork of the unixfreak data pack. From the root of a `redeclipse/base` clone with
its submodules:

    cd data/unixfreak
    git fetch https://github.com/Jigoku/redeclipse-unixfreak.git sandworm
    git checkout -b sandworm FETCH_HEAD
    git fetch https://github.com/Jigoku/redeclipse-unixfreak.git sandworm-handover
    git archive FETCH_HEAD | tar x -C ../..

The last line puts this folder in `scripts/sandworm`, where the test script is run from.

### See it in game

Start the game from the repo and enter these in the console:

    exec scripts/sandworm/test.cfg
    wormtest

| Command | What it does |
|---|---|
| `wormtest` | Opens an empty map with two posed worms on the floor. You start high above, so fly down |
| `wormhere` | Puts both worms around you in the map you're in. Don't save the map afterwards |
| `wormidle`, `wormopen`, `wormopening`, `wormbite` | Animate the heads |
| `wormview 0`, `1` or `2` | Opens a window with the head in each set of colours. `wormview` alone closes it |

Worms placed this way stay still, and have one colour all over because map entities can't set the four separately.

## Using the model

Everything here is in world units, in engine space, for a piece at yaw 0 and pitch 0, which faces +Y with up as +Z. Multiply
distances by the worm's scale.

![Two pieces at a joint](previews/3_joint.png)

### Joining the pieces

- **Each piece's origin is the joint it turns about**, on the centre line of the body. For the body and tail that is the front
  joint. For the head it is the rear one.
- The head and the first body share the same joint. After that, **joints are 40 units apart**.
- A body's rear joint is at `origin + 40 * (sin(yaw)*cos(pitch), -cos(yaw)*cos(pitch), -sin(pitch))`.
  It is also the tag `tag_link`.
- **Bend at most 25 degrees at a joint**, in any direction. Plates touch at 28. The tightest curve that allows is a radius of about 92.
- **Roll is free.** The armour repeats every 60 degrees, and the jaws and eyes every 120.
- **Draw each piece as its own model**, with its own position, yaw and pitch. Chaining them with `modelattach` adds the pitch again at each piece.

### Sizes

| | Front to back, from the origin | Across | Triangles | LOD 1 | LOD 2 |
|---|---|---|---|---|---|
| head | 87 ahead to 6 behind | 52, or 68 over the eye hoods | 3812 | 2076 | 813 |
| body | 9 ahead to 46 behind | 43, or 49 at the skirt | 1056 | 630 | 204 |
| tail | 9 ahead to 86 behind | 43 | 996 | 540 | 228 |

- **Length:** 173 + 40 for each body, so 573 with 10.
- **Mouth:** on the centre line, 44 units ahead of the head's origin, with 29 units clear. A player fits.
- **Open jaws** reach 66 units out from the centre line, so they dip into the ground if the head is lower than that.

### Animations

| Action | Length | Bound to | What it does |
|---|---|---|---|
| `idle` | 3.00 s, loops | `idle`, `mapmodel` | Jaws stir, rings of teeth turn slowly |
| `open` | 0.77 s | `trigger on` | Jaws swing wide open |
| `bite` | 0.47 s | `trigger off` | Starts wide open, shuts at 0.23 s |

They run on into each other: idle, open, bite, idle. The engine has no animation names for opening and biting, so those two use
the trigger names for now. Stage 2 should add proper ones to `animnames[]` in `src/game/game.h` and change the head's three `iqm.cfg` files.

### Colours

Set the four through `modelstate.material`, in this order, on every piece. These are the three sets from the previews:

| `wormview` | 1 armour | 2 accents | 3 small lights | 4 eyes |
|---|---|---|---|---|
| 0 | `0xD9CCB4` | `0xA83428` | `0x2864FF` | `0x28E0FF` |
| 1 | `0x5A5C62` | `0xF08820` | `0xFF2018` | `0xFF3010` |
| 2 | `0xD0D8DC` | `0x206A70` | `0x2864FF` | `0xC8FF30` |

Teeth and drill stay steel whatever the colours. The eyes pulse by themselves every 2 seconds.

### Worth knowing

- The models have no collision of their own. Hits and swallowing are up to the code.
- Faces are one-sided, so a body or tail looks hollow from the front until a piece is ahead of it.
- Keep `iqmpitch "" 1` in the `iqm.cfg` files. Without it the pieces ignore pitch.

## A way to build it

This comes from reading the code, and none of it has been tried. Use what helps.

**Make the head an actor and let the body follow its trail.** The AI, server and network then only deal with the head, as for any other
actor. Each client already receives the head's position, so it can remember the path and lay the body along it with no new messages.
Clients may differ slightly, which is fine because the shooter's client decides what it hit.

Building 1 to 4 gives a coloured worm that roams. 5 and 6 make it part of the match.

**1. A new actor type** (`src/game/player.h`, `playerdef.h`)
- Add it at the end of `A_ENUM`, so the actor numbers in existing maps don't change. It needs a row in `actors[]`, a set of abilities
  (move, damage and float, as the janitor has) and a column in every per-actor table. There are 188, so this is mostly typing.
- Raise `VERSION_GAME` in `game.h`.
- `checkenemies()` in `aiman.h` already keeps one environment actor alive for each `actor` entity in the map, so spawning may need no code.
  octavus will need that entity.

**2. Steering and movement** (`src/game/ai.cpp`, `physics.cpp`)
- Use the floating movement of the janitor and drone, with the centre line about 24 to 27 units above the sand. Only the head needs to collide with the world.
- **Limit how fast it turns**, as the janitor can turn on the spot and that would fold the worm. Half a degree for each unit travelled,
  yaw and pitch together, keeps joints at about 20 degrees.
- With such wide turns it must steer toward a point well ahead, and count a waypoint as reached from about 120 units away.
- Waypoints also run indoors. Skip any without open sky and about 30 units of room on each side.
- Floating actors follow the height of the waypoints and not the ground between, so check how it rides over dunes.

**3. The body** (`src/game/game.cpp`)
- Keep at least 500 units of trail for 10 bodies. Start it as a straight line behind the head on spawning or teleporting.
- Place each joint on the trail 40 units from the last **in a straight line**, not 40 along the curve, or gaps open.
- In `renderplayers()`, draw the extra pieces with `rendermodel()` and no `dynent`, which holds the animation state of one model only.
- Draw the head at the centre of the actor. `getplayerstate()` places models at the feet.
- Load `body` and `tail` in advance, as the game only knows about the actor's own model.

**4. Colours** (`src/game/game.cpp`)
- `getplayermaterials()` gives actors team tones and the colour of their weapon. Give the worm its own four, set by the server.

**5. A solid body** (`src/engine/physics.cpp`, `src/game/physics.cpp`, `projs.cpp`)
- An actor is a single upright cylinder, so at first only the head can be hit.
- `checkdynentcache()` and `pltracecollide()` only look near an actor's position. `shotreach()` already widens that for players lying flat.
- Then test every piece in `checkcollide()` and `checktracecollide()` for shots, and in `plcollide()` for players.
- In `radialeffect()`, use the nearest piece only, so an explosion hurts it once.

**6. Dying and returning**
- Set `spawndelay` for the respawn, and handle instagib in `gethealth()`, which the client and server each have.
- Bots already leave environment actors alone unless they carry a prize, in `targetable()`.

## Changing the model

Only needed to change its shape, textures or animations. It takes Blender, Python with Pillow and numpy, and the `iqm` compiler
(github.com/lsalzman/iqm). Run these in `scripts/sandworm`:

    blender --background --python build.py
    python3 paint.py
    blender --background --python build.py -- 1
    blender --background --python build.py -- 2
    python3 stage.py <data folder> <path to iqm>

`stage.py` writes the models and every `iqm.cfg`, so change settings there or they will be overwritten. `check.py` measures how far the
joints bend and the mouth's width.
