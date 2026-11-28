`timescale 1 ps/1 ps
`define RND ($random(seed) & 32'h7fffffff)
`define PCT (`RND % 1000)

module tb();
  integer seed = 1;
  integer i, r;
  integer RESET_P = 2;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg reset;
  reg start;
  reg [7:0] data;
  wire tx_ref, tx_dut;
  integer errors_tx = 0, errortime_tx = 0;
  wire busy_ref, busy_dut;
  integer errors_busy = 0, errortime_busy = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .start(start), .data(data), .tx(tx_ref), .busy(busy_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .start(start), .data(data), .tx(tx_dut), .busy(busy_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (tx_ref !== (tx_ref ^ tx_dut ^ tx_ref)) begin
        if (errors_tx == 0) errortime_tx = $time;
        errors_tx = errors_tx + 1; bad = 1;
      end
      if (busy_ref !== (busy_ref ^ busy_dut ^ busy_ref)) begin
        if (errors_busy == 0) errortime_busy = $time;
        errors_busy = errors_busy + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    start = 0;
    data = 0;
    for (i = 0; i < 1500; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
      start = (`PCT < 80);
      data = (`RND & 8'hff);
      #4 check;
    end
    if (errors_tx) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "tx", errors_tx, errortime_tx);
    else $display("Hint: Output '%s' has no mismatches.", "tx");
    if (errors_busy) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "busy", errors_busy, errortime_busy);
    else $display("Hint: Output '%s' has no mismatches.", "busy");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
