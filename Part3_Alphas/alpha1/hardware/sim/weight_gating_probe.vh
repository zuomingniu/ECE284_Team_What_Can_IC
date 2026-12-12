// Optional testbench probes for the zero-weight A/B experiment.
// Sample settled RTL values at falling edges to avoid NBA ordering and glitches.
function automatic integer probe_flips(input [BW-1:0] bits);
    integer bit_index;
    begin
        probe_flips = 0;
        for (bit_index=0; bit_index<BW; bit_index=bit_index+1)
            probe_flips = probe_flips + bits[bit_index];
    end
endfunction

genvar probe_row, probe_col;
generate
    for (probe_row=1; probe_row<=ROWS; probe_row=probe_row+1) begin : probe_rows
        for (probe_col=1; probe_col<=COLS; probe_col=probe_col+1) begin : probe_cols
            `define GATE_TILE dut.datapath.processing_array.row_num[probe_row].mac_row_instance.col_num[probe_col].mac_tile_instance
            wire [BW-1:0] operand = `GATE_TILE.mac_instance.a;
            wire [BW-1:0] weight = `GATE_TILE.b_q;
            wire [BW-1:0] east = `GATE_TILE.out_e;
            wire valid = `GATE_TILE.inst_q[1];
            `undef GATE_TILE

            reg have_previous = 0, previous_valid = 0;
            reg [BW-1:0] previous_operand, previous_weight, previous_east;
            integer active_samples = 0, zero_weight_samples = 0;
            integer active_flips = 0, zero_weight_flips = 0;
            integer total_flips = 0, east_flips = 0, weight_flips = 0;

            always @(negedge clk) begin
                if ((^{operand, weight, east}) === 1'bx) begin
                    have_previous = 0;
                    if (valid === 1'b1)
                        $fatal(1, "unknown operand while executing at PE [%0d,%0d]", probe_row, probe_col);
                end else begin
                    if (valid === 1'b1) begin
                        active_samples = active_samples + 1;
                        if (weight == 0)
                            zero_weight_samples = zero_weight_samples + 1;
                        if (operand !== ((ZERO_WEIGHT_GATING && weight == 0) ? {BW{1'b0}} : east))
                            $fatal(1, "wrong isolated operand at PE [%0d,%0d]", probe_row, probe_col);
                    end
                    if (have_previous) begin
                        total_flips = total_flips + probe_flips(operand ^ previous_operand);
                        east_flips = east_flips + probe_flips(east ^ previous_east);
                        weight_flips = weight_flips + probe_flips(weight ^ previous_weight);
                        if (valid === 1'b1 && previous_valid && weight == previous_weight) begin
                            active_flips = active_flips + probe_flips(operand ^ previous_operand);
                            if (weight == 0)
                                zero_weight_flips = zero_weight_flips + probe_flips(operand ^ previous_operand);
                        end
                    end
                    have_previous = 1;
                    previous_valid = valid === 1'b1;
                    previous_operand = operand;
                    previous_weight = weight;
                    previous_east = east;
                end
            end

            final begin
                $display("WEIGHT_GATE_TILE %0d %0d %0d %0d %0d %0d %0d %0d %0d",
                         probe_row, probe_col, active_samples, zero_weight_samples,
                         active_flips, zero_weight_flips, total_flips, east_flips, weight_flips);
            end
        end
    end
endgenerate
