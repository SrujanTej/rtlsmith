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
  reg button_raw;
  wire button_clean_ref, button_clean_dut;
  integer errors_button_clean = 0, errortime_button_clean = 0;
  wire press_ref, press_dut;
  integer errors_press = 0, errortime_press = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .button_raw(button_raw), .button_clean(button_clean_ref), .press(press_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .button_raw(button_raw), .button_clean(button_clean_dut), .press(press_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (button_clean_ref !== (button_clean_ref ^ button_clean_dut ^ button_clean_ref)) begin
        if (errors_button_clean == 0) errortime_button_clean = $time;
        errors_button_clean = errors_button_clean + 1; bad = 1;
      end
      if (press_ref !== (press_ref ^ press_dut ^ press_ref)) begin
        if (errors_press == 0) errortime_press = $time;
        errors_press = errors_press + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    button_raw = 0;
    for (i = 0; i < 800; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
    if (i == 0 || `PCT < 350)
      button_raw = (`PCT < 500);
      #4 check;
    end
    if (errors_button_clean) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "button_clean", errors_button_clean, errortime_button_clean);
    else $display("Hint: Output '%s' has no mismatches.", "button_clean");
    if (errors_press) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "press", errors_press, errortime_press);
    else $display("Hint: Output '%s' has no mismatches.", "press");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
