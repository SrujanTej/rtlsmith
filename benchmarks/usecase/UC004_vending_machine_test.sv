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
  reg nickel;
  reg dime;
  wire dispense_ref, dispense_dut;
  integer errors_dispense = 0, errortime_dispense = 0;
  wire change_ref, change_dut;
  integer errors_change = 0, errortime_change = 0;
  wire [4:0] credit_ref, credit_dut;
  integer errors_credit = 0, errortime_credit = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .nickel(nickel), .dime(dime), .dispense(dispense_ref), .change(change_ref), .credit(credit_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .nickel(nickel), .dime(dime), .dispense(dispense_dut), .change(change_dut), .credit(credit_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (dispense_ref !== (dispense_ref ^ dispense_dut ^ dispense_ref)) begin
        if (errors_dispense == 0) errortime_dispense = $time;
        errors_dispense = errors_dispense + 1; bad = 1;
      end
      if (change_ref !== (change_ref ^ change_dut ^ change_ref)) begin
        if (errors_change == 0) errortime_change = $time;
        errors_change = errors_change + 1; bad = 1;
      end
      if (credit_ref !== (credit_ref ^ credit_dut ^ credit_ref)) begin
        if (errors_credit == 0) errortime_credit = $time;
        errors_credit = errors_credit + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    nickel = 0;
    dime = 0;
    for (i = 0; i < 600; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
      nickel = (`PCT < 300);
      dime = (`PCT < 250);
      #4 check;
    end
    if (errors_dispense) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "dispense", errors_dispense, errortime_dispense);
    else $display("Hint: Output '%s' has no mismatches.", "dispense");
    if (errors_change) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "change", errors_change, errortime_change);
    else $display("Hint: Output '%s' has no mismatches.", "change");
    if (errors_credit) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "credit", errors_credit, errortime_credit);
    else $display("Hint: Output '%s' has no mismatches.", "credit");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
