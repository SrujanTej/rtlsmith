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
  reg [7:0] temp;
  reg [7:0] setpoint;
  wire heater_ref, heater_dut;
  integer errors_heater = 0, errortime_heater = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .temp(temp), .setpoint(setpoint), .heater(heater_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .temp(temp), .setpoint(setpoint), .heater(heater_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (heater_ref !== (heater_ref ^ heater_dut ^ heater_ref)) begin
        if (errors_heater == 0) errortime_heater = $time;
        errors_heater = errors_heater + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    temp = 0;
    setpoint = 0;
    for (i = 0; i < 1000; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
    if (i == 0 || `PCT < 400)
      temp = (93 + (`RND % 25));
    if (i == 0 || `PCT < 20)
      setpoint = (100 + (`RND % 11));
      #4 check;
    end
    if (errors_heater) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "heater", errors_heater, errortime_heater);
    else $display("Hint: Output '%s' has no mismatches.", "heater");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
