module RefModule (input clk, input reset, input enable, output [3:0] gray);
  reg [3:0] cnt;
  always @(posedge clk) begin
    if (reset) cnt <= 4'd0;
    else if (enable) cnt <= cnt + 4'd1;
  end
  assign gray = cnt ^ (cnt >> 1);
endmodule
