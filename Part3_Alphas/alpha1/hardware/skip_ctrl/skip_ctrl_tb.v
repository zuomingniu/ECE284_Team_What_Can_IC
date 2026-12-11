`timescale 1ns/1ps
module skip_ctrl_tb #(
    parameter H=6, W=6, K=3
);
    localparam NOUT = (H-K+1)*(W-K+1);
    localparam TAP_W = (K*K > 1) ? $clog2(K*K) : 1;
    localparam L1_W = (H*W > 1) ? $clog2(H*W) : 1;
    localparam DST_W = (K*K*NOUT > 1) ? $clog2(K*K*NOUT) : 1;
    localparam MAP_WORDS = (H*W+31)/32;
    reg clk=0;
    always #5 clk = ~clk;
    reg reset=1, bitmap_we=0, start=0;
    reg [31:0] bitmap_data=0;
    reg [TAP_W-1:0] tap=0;
    wire issue_valid, tap_empty, done;
    wire [L1_W-1:0] l1_addr;
    wire [DST_W-1:0] psum_dst;
    skip_ctrl #(.H(H), .W(W), .K(K)) dut (
        .clk(clk), .reset(reset), .bitmap_we(bitmap_we), .bitmap_data(bitmap_data),
        .start(start), .tap(tap), .issue_valid(issue_valid), .l1_addr(l1_addr),
        .psum_dst(psum_dst), .tap_empty(tap_empty), .done(done)
    );

    integer fd, case_count, case_id, tap_id, word_id, entries, expected_addr, expected_dst;
    integer elapsed, issued, total, empty_count;
    reg [MAP_WORDS*32-1:0] bitmap;
    string vectors;
    task clock_step;
        begin @(posedge clk); #1; @(negedge clk); end
    endtask

    initial begin
        if (!$value$plusargs("VECTORS=%s", vectors)) vectors = "skip_vectors.txt";
        fd = $fopen(vectors, "r");
        if (!fd || $fscanf(fd,"%d",case_count) != 1) $fatal(1, "cannot read vectors");
        repeat (2) clock_step();
        reset = 0;
        clock_step();

        for (case_id=0; case_id<case_count; case_id=case_id+1) begin
            if ($fscanf(fd,"%h",bitmap) != 1) $fatal(1, "missing bitmap");
            for (word_id=0; word_id<MAP_WORDS; word_id=word_id+1) begin
                bitmap_we = 1;
                bitmap_data = bitmap[word_id*32 +: 32];
                clock_step();
                if ({done,issue_valid,tap_empty} !== 3'b000) $fatal(1, "unexpected event during bitmap load");
            end
            bitmap_we = 0;
            total = 0;
            empty_count = 0;
            for (tap_id=0; tap_id<K*K; tap_id=tap_id+1) begin
                if ($fscanf(fd,"%d",entries) != 1) $fatal(1, "missing count");
                tap = tap_id[TAP_W-1:0];
                start = 1;
                clock_step();
                if ({done,issue_valid,tap_empty} !== 3'b000) $fatal(1, "unexpected event on start");
                start = 0;
                issued = 0;
                for (elapsed=1; elapsed<=NOUT+3; elapsed=elapsed+1) begin
                    clock_step();
                    if (issued > 0 && issued < entries && issue_valid !== 1'b1)
                        $fatal(1, "bubble in a nonempty issue stream");
                    if (issue_valid) begin
                        if (issued == 0 && elapsed != 3) $fatal(1, "unexpected first-issue latency");
                        if (issued >= entries || $fscanf(fd,"%d%d",expected_addr,expected_dst) != 2)
                            $fatal(1, "extra issue or missing golden pair");
                        if (l1_addr !== expected_addr[L1_W-1:0] ||
                            psum_dst !== expected_dst[DST_W-1:0])
                            $fatal(1, "case=%0d tap=%0d issue=%0d got=(%0d,%0d) expected=(%0d,%0d)",
                                case_id,tap_id,issued,l1_addr,psum_dst,expected_addr,expected_dst);
                        issued = issued+1;
                        if (done !== (issued == entries)) $fatal(1, "done not aligned with final issue");
                    end
                    if (tap_empty !== (done && entries == 0)) $fatal(1, "incorrect tap_empty");
                    if (done) begin
                        if (entries == 0 && elapsed != 3) $fatal(1, "unexpected empty-tap latency");
                        if (issued != entries) $fatal(1, "missing issues");
                        elapsed = NOUT+4;
                    end
                end
                if (done !== 1'b1) $fatal(1, "timeout waiting for done");
                total = total+issued;
                empty_count = empty_count+(issued==0);
                $display("case=%0d tap=%0d issues=%0d", case_id,tap_id,issued);
            end
            $display("PASS case=%0d issued=%0d empty_taps=%0d", case_id,total,empty_count);
        end
        $display("PASS SKIP CONTROLLER: ordered address pairs, no issue bubbles, correct completion");
        $fclose(fd);
        $finish;
    end
endmodule
