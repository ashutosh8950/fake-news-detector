# E1 global style features

These are global Logistic Regression coefficient features, not text excerpts. Negative coefficients push toward the production fake class (0); positive coefficients push toward the real class (1). Artifact flags are heuristic review flags, not proof of causation.

## Toward fake

| feature | coefficient | review flag |
|---|---:|---|
| `image` | `-12.369037` | artifact candidate |
| `feature image` | `-9.456086` | artifact candidate |
| `feature` | `-9.013256` | artifact candidate |
| `video` | `-8.510556` | artifact candidate |
| `gop` | `-7.658921` | content/unclear |
| `don` | `-7.428124` | content/unclear |
| `obama` | `-7.339707` | content/unclear |
| `watch` | `-7.310059` | artifact candidate |
| `president trump` | `-6.947248` | content/unclear |
| `read` | `-6.866956` | artifact candidate |
| `getty` | `-6.682821` | artifact candidate |
| `getty image` | `-6.506530` | artifact candidate |
| `com` | `-6.372773` | artifact candidate |
| `doesn` | `-6.361551` | content/unclear |
| `break` | `-6.257014` | content/unclear |
| `didn` | `-6.116326` | content/unclear |
| `america` | `-5.857176` | content/unclear |
| `go` | `-5.547546` | content/unclear |
| `pic` | `-5.445157` | content/unclear |
| `twitter com` | `-5.338916` | artifact candidate |
| `pic twitter` | `-5.334955` | artifact candidate |
| `isn` | `-5.330469` | content/unclear |
| `president obama` | `-5.329724` | content/unclear |
| `isis` | `-5.248602` | content/unclear |
| `like` | `-4.831758` | content/unclear |

Artifact candidates: **11/25**.


## Toward real

| feature | coefficient | review flag |
|---|---:|---|
| `reuters` | `21.126194` | artifact candidate |
| `say` | `15.255270` | content/unclear |
| `reuter` | `13.881718` | content/unclear |
| `washington reuters` | `11.699349` | artifact candidate |
| `washington` | `7.547854` | artifact candidate |
| `president donald` | `7.140099` | content/unclear |
| `wednesday` | `7.130096` | content/unclear |
| `tuesday` | `6.459081` | content/unclear |
| `minister` | `5.924639` | content/unclear |
| `thursday` | `5.854716` | content/unclear |
| `monday` | `5.640150` | content/unclear |
| `reuters president` | `5.370290` | artifact candidate |
| `friday` | `5.156452` | content/unclear |
| `say statement` | `5.046304` | content/unclear |
| `spokesman` | `5.020595` | content/unclear |
| `nov` | `4.722015` | content/unclear |
| `republican` | `4.333026` | content/unclear |
| `government` | `4.228000` | content/unclear |
| `representative` | `4.153439` | content/unclear |
| `presidential` | `4.045504` | content/unclear |
| `statement` | `4.030537` | content/unclear |
| `seek` | `3.933415` | content/unclear |
| `election` | `3.831357` | content/unclear |
| `trump say` | `3.817014` | content/unclear |
| `tell reporter` | `3.782094` | content/unclear |

Artifact candidates: **4/25**.


## Finding

`reuters` and `washington reuters` are among the strongest real-direction features. Many fake-direction features are web-page leftovers, including image credits, embedded-tweet text, and `watch`/`read` prompts. This is consistent with the shortcut-learning result documented in `experiments/phase_c/RESULTS.md`. These features explain the style score only; they do not establish truth.
