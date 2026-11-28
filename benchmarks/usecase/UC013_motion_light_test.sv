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
  reg motion;
  reg ambient_dark;
  wire light_ref, light_dut;
  integer errors_light = 0, errortime_light = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .motion(motion), .ambient_dark(ambient_dark), .light(light_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .motion(motion), .ambient_dark(ambient_dark), .light(light_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (light_ref !== (light_ref ^ light_dut ^ light_ref)) begin
        if (errors_light == 0) errortime_light = $time;
        errors_light = errors_light + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    motion = 0;
    ambient_dark = 0;
    for (i = 0; i < 1000; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
      motion = (`PCT < 80);
    if (i == 0 || `PCT < 50)
      ambient_dark = (`PCT < 700);
      #4 check;
    end
    if (errors_light) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "light", errors_light, errortime_light);
    else $display("Hint: Output '%s' has no mismatches.", "light");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
