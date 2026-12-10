// Created by prof. Mingu Kang @VVIP Lab in UCSD ECE department
// Please do not spread this code without permission
module mac_tile (clk, out_s, in_w, out_e, in_n, inst_w, inst_e, reset);
  parameter bw = 4;
  parameter psum_bw = 16;
  parameter ZERO_WEIGHT_GATING = 0;

  input clk, reset;
  input [bw-1:0] in_w;
  input [psum_bw-1:0] in_n;
  input [1:0] inst_w;
  output [bw-1:0] out_e;
  output [psum_bw-1:0] out_s;
  output [1:0] inst_e;

  reg [1:0] inst_q;
  reg [bw-1:0] a_q, b_q;
  reg [psum_bw-1:0] c_q;
  reg load_ready_q;
  wire [psum_bw-1:0] mac_out;
  wire [bw-1:0] local_activation, multiplier_activation;

  assign out_e = a_q;
  assign inst_e = inst_q;
  assign out_s = mac_out;

  generate if (ZERO_WEIGHT_GATING) begin : zero_weight_gate
    reg weight_nonzero_q;

    // Decode on the same edge that loads b_q. This keeps the weight
    // zero detector off the execute path.
    always @(posedge clk) begin
      if (reset)
        weight_nonzero_q <= 1'b0;
      else if (load_ready_q && inst_w[0])
        weight_nonzero_q <= |in_w;
    end

    // Only isolate this multiplier. The east link still forwards a_q.
    assign multiplier_activation = local_activation & {bw{weight_nonzero_q}};
  end else begin : ungated
    assign multiplier_activation = local_activation;
  end endgenerate

`ifdef OPERAND_ISOLATION
  // Alpha direction 2: the multiplier keeps the last nonzero activation and a zero
  // activation bypasses the product, so zero operands cause no multiplier switching.
  reg [bw-1:0] a_mul_q;
  reg a_zero_q;
  wire [psum_bw-1:0] product_sum;

  always @(posedge clk) begin
    if (reset) begin
      a_mul_q <= 0;
      a_zero_q <= 1'b1;
    end else if (|inst_w) begin
      a_zero_q <= (in_w == 0);
      if (in_w != 0) a_mul_q <= in_w;
    end
  end

  assign local_activation = a_mul_q;
  mac #(.bw(bw), .psum_bw(psum_bw)) mac_instance (
    .a(multiplier_activation), .b(b_q), .c(c_q), .out(product_sum)
  );
  assign mac_out = a_zero_q ? c_q : product_sum;
`else
  assign local_activation = a_q;
  mac #(.bw(bw), .psum_bw(psum_bw)) mac_instance (
    .a(multiplier_activation), .b(b_q), .c(c_q), .out(mac_out)
  );
`endif

  always @(posedge clk) begin
    if (reset) begin
      inst_q <= 2'b00;
      load_ready_q <= 1'b1;
      a_q <= 0;
      b_q <= 0;
      c_q <= 0;
    end else begin
      inst_q[1] <= inst_w[1];
      c_q <= in_n;
      if (|inst_w)
        a_q <= in_w;

      // Hold the load bit back on the edge that captures this PE's weight.
      if (!load_ready_q) begin
        inst_q[0] <= inst_w[0];
      end else if (inst_w[0]) begin
        b_q <= in_w;
        load_ready_q <= 1'b0;
      end
    end
  end
endmodule
