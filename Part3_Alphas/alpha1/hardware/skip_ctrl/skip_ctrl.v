module skip_ctrl #(
    parameter H = 6,
    parameter W = 6,
    parameter K = 3,
    parameter L1_ADDR_W = (H*W > 1) ? $clog2(H*W) : 1,
    parameter PSUM_DST_W = (K*K*(H-K+1)*(W-K+1) > 1) ?
        $clog2(K*K*(H-K+1)*(W-K+1)) : 1,
    parameter TAP_W = (K*K > 1) ? $clog2(K*K) : 1
)(
    input wire clk, reset,
    input wire bitmap_we,
    input wire [31:0] bitmap_data,
    input wire start,
    input wire [TAP_W-1:0] tap,
    output reg issue_valid,
    output reg [L1_ADDR_W-1:0] l1_addr,
    output reg [PSUM_DST_W-1:0] psum_dst,
    output reg tap_empty,
    output reg done
);
    localparam OUT_H = H-K+1, OUT_W = W-K+1, NOUT = OUT_H*OUT_W;
    localparam MAP_WORDS = (H*W+31)/32;
    localparam LOAD_W = (MAP_WORDS > 1) ? $clog2(MAP_WORDS) : 1;
    localparam PICK_W = (NOUT > 1) ? $clog2(NOUT) : 1;
    localparam Y_BITS = (H > 1) ? $clog2(H) : 1;
    localparam X_BITS = (W > 1) ? $clog2(W) : 1;
    localparam ROW_COUNT_W = $clog2(W+1);

    reg [LOAD_W-1:0] load_word;
    wire [MAP_WORDS*32-1:0] occupancy;
    reg busy, selecting;
    reg [NOUT-1:0] pending;
    reg [Y_BITS-1:0] tap_y;
    reg [X_BITS-1:0] tap_x;
    reg [PSUM_DST_W-1:0] dst_base;

    // The SRAM reader pulses bitmap_we for each returned word, low word first.
    genvar word_id, py, px;
    generate
        for (word_id = 0; word_id < MAP_WORDS; word_id = word_id+1) begin : bitmap_word
            reg [31:0] bits;
            always @(posedge clk) begin
                if (reset) bits <= 0;
                else if (!busy && bitmap_we && load_word == word_id) bits <= bitmap_data;
            end
            assign occupancy[word_id*32 +: 32] = bits;
        end
    endgenerate

    wire [Y_BITS-1:0] start_y = tap / K;
    wire [X_BITS-1:0] start_x = tap % K;
    // Decode the tap once and select from the K*K legal offsets per output.
    wire [K*K-1:0] tap_select;
    wire [NOUT-1:0] window;
    genvar t;
    generate
        for (t = 0; t < K*K; t = t+1) begin : select_tap
            assign tap_select[t] = (tap == t);
        end
        for (py = 0; py < OUT_H; py = py+1) begin : window_row
            for (px = 0; px < OUT_W; px = px+1) begin : window_col
                wire [K*K-1:0] present;
                for (t = 0; t < K*K; t = t+1) begin : offset
                    assign present[t] = tap_select[t] &&
                        occupancy[(py + t/K)*W + px + t%K];
                end
                assign window[py*OUT_W+px] = |present;
            end
        end
    endgenerate

    wire [NOUT-1:0] remaining = pending & (pending - 1'b1);
    wire has_word = |pending;
    reg [PICK_W-1:0] pick;
    integer p;
    always @* begin
        pick = 0;
        // Smallest set bit is the next output in the existing tap order.
        for (p = NOUT-1; p >= 0; p = p-1)
            if (pending[p]) pick = p[PICK_W-1:0];
    end

    reg select_valid, select_last;
    reg [Y_BITS-1:0] source_y;
    reg [X_BITS-1:0] source_x;
    reg [PSUM_DST_W-1:0] selected_dst;

    // Register per-row population counts before summing the rows.
    function [ROW_COUNT_W-1:0] count_row;
        input [W-1:0] bits;
        input row_before;
        input same_row;
        input [X_BITS-1:0] column;
        integer x;
        begin
            count_row = 0;
            for (x = 0; x < W; x = x+1)
                if (bits[x] && (row_before || (same_row && x < column)))
                    count_row = count_row + 1'b1;
        end
    endfunction

    reg [ROW_COUNT_W-1:0] row_count [0:H-1];
    generate
        for (py = 0; py < H; py = py+1) begin : prefix_row
            always @(posedge clk)
                if (select_valid)
                    row_count[py] <= count_row(occupancy[py*W +: W],
                        py < source_y, py == source_y, source_x);
        end
    endgenerate

    reg [L1_ADDR_W-1:0] rank;
    integer row_id;
    always @* begin
        rank = 0;
        for (row_id = 0; row_id < H; row_id = row_id+1)
            rank = rank + row_count[row_id];
    end

    reg rank_valid, rank_last;
    reg [PSUM_DST_W-1:0] ranked_dst;
    always @(posedge clk) begin
        if (reset) begin
            load_word <= 0;
            busy <= 0;
            selecting <= 0;
            pending <= 0;
            select_valid <= 0;
            select_last <= 0;
            rank_valid <= 0;
            rank_last <= 0;
            issue_valid <= 0;
            tap_empty <= 0;
            done <= 0;
            l1_addr <= 0;
            psum_dst <= 0;
        end else begin
            if (!busy && bitmap_we)
                load_word <= (load_word == MAP_WORDS-1) ? 0 : load_word + 1'b1;

            if (!busy && start && !bitmap_we) begin
                pending <= window;
                dst_base <= tap * NOUT;
                tap_y <= start_y;
                tap_x <= start_x;
                busy <= 1;
                selecting <= 1;
            end
            if (selecting) begin
                pending <= remaining;
                selecting <= |remaining;
                source_y <= tap_y + pick / OUT_W;
                source_x <= tap_x + pick % OUT_W;
                selected_dst <= dst_base + pick;
            end
            select_valid <= selecting && has_word;
            select_last <= selecting && !(|remaining);

            rank_valid <= select_valid;
            rank_last <= select_last;
            if (select_valid) ranked_dst <= selected_dst;

            issue_valid <= rank_valid;
            done <= rank_last;
            tap_empty <= rank_last && !rank_valid;
            if (rank_valid) begin
                l1_addr <= rank;
                psum_dst <= ranked_dst;
            end
            if (rank_last) busy <= 0;
        end
    end
endmodule
