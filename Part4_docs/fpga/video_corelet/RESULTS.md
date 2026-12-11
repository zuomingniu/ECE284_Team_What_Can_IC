# Part 2 video corelet FPGA characterization

Source: ECE284_Team_What_Can_IC at f15945c. Quartus Prime Lite 19.1.0 Build 670 Patch 0.02std, Cyclone IV GX EP4CGX150DF31I7AD, seed 1, top-level corelet. Quartus completed synthesis, fit, assembly, timing and power analysis. See [Quartus report extract](quartus_report_extract.txt).

| Metric | Vanilla | Video |
|---|---:|---:|
| Logic elements | 17,178 | 29,275 (+70.4%) |
| Combinational functions | 12,093 | 20,138 |
| Dedicated logic registers | 12,098 | 21,130 (+74.7%) |
| Embedded memory bits | 0 | 0 |
| Real input pins / virtual output pins | 199 / 389 | 334 / 773 |
| Fmax, Slow 1200 mV 100 C | 111.82 MHz | 104.11 MHz |
| Fmax, Slow 1200 mV -40 C | 127.50 MHz | 119.26 MHz |
| Setup / hold at 100 MHz, Slow 100 C | +1.057 / +0.395 ns | +0.395 / +0.380 ns |
| Setup / hold at 100 MHz, Slow -40 C | +2.157 / +0.325 ns | +1.615 / +0.313 ns |
| Setup / hold at 100 MHz, Fast -40 C | +5.874 / +0.167 ns | +5.429 / +0.161 ns |
| Total thermal power | 395.47 mW | 585.70 mW |
| Core dynamic power | 218.67 mW | 375.69 mW |
| Core static power | 119.81 mW | 120.64 mW |
| I/O power | 56.99 mW | 89.36 mW |

The 32-bit video OFIFO occupies 19,735 LEs and 16,497 registers in the fitted hierarchy. Widening its eight 64-entry data lanes from 16 to 32 bits adds 8,192 storage bits. The video design also adds signed-activation control and a shift-and-add SFU. The fitted comparison measures the full video revision; the changes were not individually synthesized. The virtual-pin policy is identical across revisions, and the wider video input bundle fits entirely in real pins. Its I/O power includes more real inputs. Setup and hold cover the defined clock; no board-level I/O delays are specified.

## Four-frame energy estimate

| Method on the video corelet | Work cycles | Total corelet energy estimate at 100 MHz |
|---|---:|---:|
| Direct | 225,736 | 1.322 mJ |
| Differential | 146,129 | 0.856 mJ |

Energy is the same vectorless 585.70 mW estimate multiplied by work cycles divided by 100 MHz. The resulting 35.3% decrease follows from runtime under the common-power assumption. The estimate excludes SRAM, host delta generation, and virtual-output drivers, and does not resolve data-dependent power differences between the two methods.

## Reproduce

Place this directory at Part4_docs/fpga/video_corelet in the f15945c checkout. Run in this directory with the Quartus 19.1 executables on PATH.

    quartus_sh --flow compile video_corelet -c video_corelet
    quartus_pow video_corelet -c video_corelet

The QSF uses 20% default input activity and the reported 12.5% internal default, with vectorless estimation and no activity file. Ambient is 25 C with the 23 mm heat sink / 200 LFPM preset and no board model. Physical I/O placement and external timing are left unspecified, as in the vanilla project.

The Quartus source set reuses the Part 2 RTL, with one local fifo_mux_2_1.v copy that adds explicit generate delimiters. The rest of that file is byte-identical to the simulation source after removing the two added lines. To verify from Part2_Diff_Processing/sim, replace ../verilog/fifo_mux_2_1.v in a temporary copy of filelist with ../../Part4_docs/fpga/video_corelet/fpga_src/fifo_mux_2_1.v. Then run the supplied testbench and vectors using that filelist.

    iverilog -g2012 -I . -s core_tb -o video.vvp -f quartus_filelist
    vvp video.vvp

The full replacement-file regression for this measurement used Vivado XSim 2017.4 after the local Icarus run progressed too slowly. The local Icarus compile and 4,000-cycle probe also succeeded.

    xvlog -sv -i . -f quartus_filelist
    xelab work.core_tb --timescale 1ns/1ps -s video_tb
    xsim video_tb -runall

XSim printed PASS VIDEO. Both paths matched all 8,192 raw scalar outputs and retained weights across the passes of each kernel tap. Summing the generated cycles.csv for stages other than verification (90) reproduces both work-cycle counts. See [simulation extract](video_simulation_extract.txt).
