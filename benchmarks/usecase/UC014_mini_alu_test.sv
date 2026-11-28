`timescale 1 ps/1 ps
`define RND ($random(seed) & 32'h7fffffff)
`define PCT (`RND % 1000)

module tb();
  integer seed = 1;
  integer i, r;
  integer RESET_P = 10;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg [7:0] a;
  reg [7:0] b;
  reg [2:0] op;
  wire [7:0] y_ref, y_dut;
  integer errors_y = 0, errortime_y = 0;
  wire carry_ref, carry_dut;
  integer errors_carry = 0, errortime_carry = 0;
  wire zero_ref, zero_dut;
  integer errors_zero = 0, errortime_zero = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.a(a), .b(b), .op(op), .y(y_ref), .carry(carry_ref), .zero(zero_ref));
  TopModule top_module1 (.a(a), .b(b), .op(op), .y(y_dut), .carry(carry_dut), .zero(zero_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (y_ref !== (y_ref ^ y_dut ^ y_ref)) begin
        if (errors_y == 0) errortime_y = $time;
        errors_y = errors_y + 1; bad = 1;
      end
      if (carry_ref !== (carry_ref ^ carry_dut ^ carry_ref)) begin
        if (errors_carry == 0) errortime_carry = $time;
        errors_carry = errors_carry + 1; bad = 1;
      end
      if (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref)) begin
        if (errors_zero == 0) errortime_zero = $time;
        errors_zero = errors_zero + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    a = 0;
    b = 0;
    op = 0;
    for (i = 0; i < 600; i = i + 1) begin
      @(negedge clk);
      a = (`RND & 8'hff);
      begin r = `RND % 6;
        if (r < 1) b = 0;
        else if (r < 2) b = 1;
        else if (r < 3) b = 255;
        else if (r < 4) b = 128;
        else if (r < 5) b = 37;
        else if (r < 6) b = 200;
      end
      op = (`RND & 3'h7);
      #4 check;
    end
    if (errors_y) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "y", errors_y, errortime_y);
    else $display("Hint: Output '%s' has no mismatches.", "y");
    if (errors_carry) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "carry", errors_carry, errortime_carry);
    else $display("Hint: Output '%s' has no mismatches.", "carry");
    if (errors_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", errors_zero, errortime_zero);
    else $display("Hint: Output '%s' has no mismatches.", "zero");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
