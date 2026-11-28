`timescale 1 ps/1 ps
`define RND ($random(seed) & 32'h7fffffff)
`define PCT (`RND % 1000)

module tb();
  integer seed = 1;
  integer i, r;
  integer RESET_P = 1;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg reset;
  reg [7:0] duty;
  wire pwm_ref, pwm_dut;
  integer errors_pwm = 0, errortime_pwm = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .duty(duty), .pwm(pwm_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .duty(duty), .pwm(pwm_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (pwm_ref !== (pwm_ref ^ pwm_dut ^ pwm_ref)) begin
        if (errors_pwm == 0) errortime_pwm = $time;
        errors_pwm = errors_pwm + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    duty = 0;
    for (i = 0; i < 3000; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
    if (i == 0 || `PCT < 10)
      duty = (`RND & 8'hff);
      #4 check;
    end
    if (errors_pwm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pwm", errors_pwm, errortime_pwm);
    else $display("Hint: Output '%s' has no mismatches.", "pwm");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
