`timescale 1 ps/1 ps
`define RND ($random(seed) & 32'h7fffffff)
`define PCT (`RND % 1000)

module tb();
  integer seed = 1;
  integer i, r;
  integer RESET_P = 10;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg reset;
  reg ped;
  wire red_ref, red_dut;
  integer errors_red = 0, errortime_red = 0;
  wire yellow_ref, yellow_dut;
  integer errors_yellow = 0, errortime_yellow = 0;
  wire green_ref, green_dut;
  integer errors_green = 0, errortime_green = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .ped(ped), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .ped(ped), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (red_ref !== (red_ref ^ red_dut ^ red_ref)) begin
        if (errors_red == 0) errortime_red = $time;
        errors_red = errors_red + 1; bad = 1;
      end
      if (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref)) begin
        if (errors_yellow == 0) errortime_yellow = $time;
        errors_yellow = errors_yellow + 1; bad = 1;
      end
      if (green_ref !== (green_ref ^ green_dut ^ green_ref)) begin
        if (errors_green == 0) errortime_green = $time;
        errors_green = errors_green + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    ped = 0;
    for (i = 0; i < 800; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
      ped = (`PCT < 150);
      #4 check;
    end
    if (errors_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", errors_red, errortime_red);
    else $display("Hint: Output '%s' has no mismatches.", "red");
    if (errors_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", errors_yellow, errortime_yellow);
    else $display("Hint: Output '%s' has no mismatches.", "yellow");
    if (errors_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", errors_green, errortime_green);
    else $display("Hint: Output '%s' has no mismatches.", "green");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
