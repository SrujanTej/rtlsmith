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
  reg [3:0] req;
  wire [3:0] grant_ref, grant_dut;
  integer errors_grant = 0, errortime_grant = 0;
  integer errors = 0, samples = 0;

  RefModule good1 (.clk(clk), .reset(reset), .req(req), .grant(grant_ref));
  TopModule top_module1 (.clk(clk), .reset(reset), .req(req), .grant(grant_dut));

  task check;
    reg bad;
    begin
      samples = samples + 1;
      bad = 0;
      if (grant_ref !== (grant_ref ^ grant_dut ^ grant_ref)) begin
        if (errors_grant == 0) errortime_grant = $time;
        errors_grant = errors_grant + 1; bad = 1;
      end
      if (bad) errors = errors + 1;
    end
  endtask

  initial begin
    reset = 1;
    req = 0;
    for (i = 0; i < 1000; i = i + 1) begin
      @(negedge clk);
    reset = (i < 2) ? 1'b1 : (`PCT < RESET_P);
      req = (`RND & 4'hf);
      #4 check;
    end
    if (errors_grant) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "grant", errors_grant, errortime_grant);
    else $display("Hint: Output '%s' has no mismatches.", "grant");
    $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
    $display("Simulation finished at %0d ps", $time);
    $display("Mismatches: %1d in %1d samples", errors, samples);
    $finish;
  end

  initial begin #10000000 $display("TIMEOUT"); $finish; end
endmodule
