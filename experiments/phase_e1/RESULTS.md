# E1 global style features

These are global Logistic Regression coefficient features, not text excerpts. Negative coefficients push toward the production fake class (0); positive coefficients push toward the real class (1). Artifact flags are heuristic review flags, not proof of causation.

## Toward fake

| feature | coefficient | review flag |
|---|---:|---|
| `image` | `-12.369037` | artifact candidate |
| `feature image` | `-9.456086` | artifact candidate |
| `feature` | `-9.013256` | content/unclear |
| `video` | `-8.510556` | content/unclear |
| `gop` | `-7.658921` | content/unclear |
| `don` | `-7.428124` | content/unclear |
| `obama` | `-7.339707` | content/unclear |
| `watch` | `-7.310059` | content/unclear |
| `president trump` | `-6.947248` | content/unclear |
| `read` | `-6.866956` | content/unclear |
| `getty` | `-6.682821` | content/unclear |
| `getty image` | `-6.506530` | artifact candidate |
| `com` | `-6.372773` | content/unclear |
| `doesn` | `-6.361551` | content/unclear |
| `break` | `-6.257014` | content/unclear |
| `didn` | `-6.116326` | content/unclear |
| `america` | `-5.857176` | content/unclear |
| `go` | `-5.547546` | content/unclear |
| `pic` | `-5.445157` | content/unclear |
| `twitter com` | `-5.338916` | content/unclear |
| `pic twitter` | `-5.334955` | content/unclear |
| `isn` | `-5.330469` | content/unclear |
| `president obama` | `-5.329724` | content/unclear |
| `isis` | `-5.248602` | content/unclear |
| `like` | `-4.831758` | content/unclear |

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

## Finding

The global coefficient lists contain both topical/content terms and source/format candidates. That means the style score can use dataset-specific writing habits alongside subject matter; these features do not establish that any individual claim is true or false. The artifact candidates should be tested with source-held-out evaluation before treating the score as a general-purpose detector.
