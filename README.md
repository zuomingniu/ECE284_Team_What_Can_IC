# ECE 284 final project

Team What Can IC: Zuoming Niu, Chaojie Ren, Haifan Zhao, Linglin Shuai, Yuxin Xie.

| Folder | What to review |
|---|---|
| [Part1_Vanilla](Part1_Vanilla/) | W4A4 training, the vanilla core and verification |
| [Part2_Diff_Processing](Part2_Diff_Processing/) | Video differential processing and per-frame results |
| [Part3_Alphas](Part3_Alphas/) | Streaming FIFO, sparse scheduling and post-poster experiments |
| [Part4_docs](Part4_docs/) | Final report location, poster, progress report and FPGA report |

Run each hardware testbench from its own `sim/` directory with
`iveri filelist` and `irun`. Each folder has the corresponding files and run instructions.

The post-poster [overlap regression](Part3_Alphas/alpha1/WEIGHT_FILL_OVERLAP.md)
checks the weight-load schedule with and without
[zero-weight operand gating](Part3_Alphas/alpha1/WEIGHT_GATING.md).

The full development scripts and the poster-day snapshot are available in the
[project history](https://github.com/ViolinConcerto/ECE284_what_can_ic/tree/c9ea3a0e018e7ac6a3d4b5c8955305a62c124aa7).
