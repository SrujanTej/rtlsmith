`timescale 1 ps/1 ps
`define RND ($random(seed) & 32'h7fffffff)
`define PCT (`RND % 1000)

module tb();
  integer seed = 1;
  integer i, r;
  integer RESET_P = 20;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg reset;
  reg [3:0] key;
  reg key_valid;
  wire unlocked_ref, unlocked_dut;
  integer errors_unlocked = 0, errortime_unlocked = 0;
  wire alarm_ref, alarm_dut;
  integer errors_alarm = 0, errortime_alarm = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .key(key), .key_valid(key_valid), .unlocked(unlocked_ref), .alarm(alarm_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .key(key), .key_valid(key_valid), .unlocked(unlocked_dut), .alarm(alarm_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (unlocked_ref !== (unlocked_ref ^ unlocked_dut ^ unlocked_ref)) begin
        if (errors_unlocked == 0) errortime_unlocked = $time;
        errors_unlocked = errors_unlocked + 1; bad = 1;
      end
      if (alarm_ref !== (alarm_ref ^ alarm_dut ^ alarm_ref)) begin
        if (errors_alarm == 0) errortime_alarm = $time;
        errors_alarm = errors_alarm + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    key = 0;
    key_valid = 0;
    @(negedge clk); reset = 1; #4 check;
    @(negedge clk); reset = 0; key_valid = 0; #4 check;
    @(negedge clk); key = 3; key_valid = 1; #4 check;
    @(negedge clk); key = 1; #4 check;
    @(negedge clk); key = 4; #4 check;
    @(negedge clk); key_valid = 0; #4 check;
    @(negedge clk); key = 3; key_valid = 1; #4 check;
    @(negedge clk); key = 3; #4 check;
    @(negedge clk); key = 1; #4 check;
    @(negedge clk); key = 4; #4 check;
    @(negedge clk); key = 9; #4 check;
    @(negedge clk); key = 9; #4 check;
    @(negedge clk); key = 9; #4 check;
    @(negedge clk); key = 3; #4 check;
    @(negedge clk); key = 1; #4 check;
    @(negedge clk); key = 4; #4 check;
    @(negedge clk); key_valid = 0; #4 check;
    for (i = 0; i < 1500; i = i + 1) begin
      @(negedge clk);
    reset = (`PCT < RESET_P);
      begin r = `RND % 11;
        if (r < 3) key = 3;
        else if (r < 6) key = 1;
        else if (r < 9) key = 4;
        else if (r < 10) key = 7;
        else if (r < 11) key = 0;
      end
      key_valid = (`PCT < 600);
      #4 check;
    end
    if (errors_unlocked) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "unlocked", errors_unlocked, errortime_unlocked);
    else $display("Hint: Output '%s' has no mismatches.", "unlocked");
    if (errors_alarm) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "alarm", errors_alarm, errortime_alarm);
    else $display("Hint: Output '%s' has no mismatches.", "alarm");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
