# Methods reproducibility checklist

Generated from the section text, the config and the run log.

| item | state | source |
|-|-|-|
| dataset | present | name the dataset |
| split | present | state the split |
| hardware | present | state the hardware |
| framework | present | state the framework and version |
| seed | present | state the random seed |
| command | present | give the command or script |
| metric | present | name the metric |
| runs | present | state how many runs |

## Parameter comparison

| parameter | config | section | status |
|-|-|-|-|
| batch_size | 32 | [32.0] | match |
| dropout | 0.1 | [0.1] | match |
| epochs | 10 | [10.0] | match |
| lr | 2e-05 | [2e-05] | match |
| seed | 42 | [42.0, 42.0] | match |
| warmup_steps | 500 | [500.0] | match |

## Findings

- none

## Values seen in the run log

- `acc` = 0.901 (log line 1)
- `batch` = 32 (log line 1)
- `lr` = 2e-05 (log line 1)
- `seed` = 42 (log line 1)
