`timescale 1 ps/1 ps
`define RND ($random(seed) & 32'h7fffffff)
`define PCT (`RND % 1000)

module tb();
  integer seed = 1;
  integer i, r;
  integer RESET_P = 5;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg reset;
  reg car_in;
  reg car_out;
  wire [3:0] count_ref, count_dut;
  integer errors_count = 0, errortime_count = 0;
  wire full_ref, full_dut;
  integer errors_full = 0, errortime_full = 0;
  wire empty_ref, empty_dut;
  integer errors_empty = 0, errortime_empty = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .car_in(car_in), .car_out(car_out), .count(count_ref), .full(full_ref), .empty(empty_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .car_in(car_in), .car_out(car_out), .count(count_dut), .full(full_dut), .empty(empty_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (count_ref !== (count_ref ^ count_dut ^ count_ref)) begin
        if (errors_count == 0) errortime_count = $time;
        errors_count = errors_count + 1; bad = 1;
      end
      if (full_ref !== (full_ref ^ full_dut ^ full_ref)) begin
        if (errors_full == 0) errortime_full = $time;
        errors_full = errors_full + 1; bad = 1;
      end
      if (empty_ref !== (empty_ref ^ empty_dut ^ empty_ref)) begin
        if (errors_empty == 0) errortime_empty = $time;
        errors_empty = errors_empty + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    car_in = 0;
    car_out = 0;
    for (i = 0; i < 800; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
      car_in = (`PCT < 450);
      car_out = (`PCT < 300);
      #4 check;
    end
    if (errors_count) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "count", errors_count, errortime_count);
    else $display("Hint: Output '%s' has no mismatches.", "count");
    if (errors_full) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "full", errors_full, errortime_full);
    else $display("Hint: Output '%s' has no mismatches.", "full");
    if (errors_empty) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "empty", errors_empty, errortime_empty);
    else $display("Hint: Output '%s' has no mismatches.", "empty");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
