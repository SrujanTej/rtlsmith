`timescale 1 ps/1 ps
`define RND ($random(seed) & 32'h7fffffff)
`define PCT (`RND % 1000)

module tb();
  integer seed = 1;
  integer i, r;
  integer RESET_P = 10;
  reg clk = 0;
  initial forever #5 clk = ~clk;

  reg engine_on;
  reg seatbelt_on;
  reg door_open;
  reg trunk_open;
  reg headlights_on;
  reg key_in;
  wire chime_ref, chime_dut;
  integer errors_chime = 0, errortime_chime = 0;
  wire door_led_ref, door_led_dut;
  integer errors_door_led = 0, errortime_door_led = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.engine_on(engine_on), .seatbelt_on(seatbelt_on), .door_open(door_open), .trunk_open(trunk_open), .headlights_on(headlights_on), .key_in(key_in), .chime(chime_ref), .door_led(door_led_ref));
  TopModule top_module1 (.engine_on(engine_on), .seatbelt_on(seatbelt_on), .door_open(door_open), .trunk_open(trunk_open), .headlights_on(headlights_on), .key_in(key_in), .chime(chime_dut), .door_led(door_led_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (chime_ref !== (chime_ref ^ chime_dut ^ chime_ref)) begin
        if (errors_chime == 0) errortime_chime = $time;
        errors_chime = errors_chime + 1; bad = 1;
      end
      if (door_led_ref !== (door_led_ref ^ door_led_dut ^ door_led_ref)) begin
        if (errors_door_led == 0) errortime_door_led = $time;
        errors_door_led = errors_door_led + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    engine_on = 0;
    seatbelt_on = 0;
    door_open = 0;
    trunk_open = 0;
    headlights_on = 0;
    key_in = 0;
    for (i = 0; i < 300; i = i + 1) begin
      @(negedge clk);
      engine_on = (`RND & 1'h1);
      seatbelt_on = (`RND & 1'h1);
      door_open = (`RND & 1'h1);
      trunk_open = (`RND & 1'h1);
      headlights_on = (`RND & 1'h1);
      key_in = (`RND & 1'h1);
      #4 check;
    end
    if (errors_chime) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "chime", errors_chime, errortime_chime);
    else $display("Hint: Output '%s' has no mismatches.", "chime");
    if (errors_door_led) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "door_led", errors_door_led, errortime_door_led);
    else $display("Hint: Output '%s' has no mismatches.", "door_led");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
