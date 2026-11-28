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
  reg engine_on;
  reg seatbelt_on;
  wire beep_ref, beep_dut;
  integer errors_beep = 0, errortime_beep = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .engine_on(engine_on), .seatbelt_on(seatbelt_on), .beep(beep_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .engine_on(engine_on), .seatbelt_on(seatbelt_on), .beep(beep_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (beep_ref !== (beep_ref ^ beep_dut ^ beep_ref)) begin
        if (errors_beep == 0) errortime_beep = $time;
        errors_beep = errors_beep + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    engine_on = 0;
    seatbelt_on = 0;
    for (i = 0; i < 600; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
      engine_on = (`PCT < 850);
      seatbelt_on = (`PCT < 250);
      #4 check;
    end
    if (errors_beep) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "beep", errors_beep, errortime_beep);
    else $display("Hint: Output '%s' has no mismatches.", "beep");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
