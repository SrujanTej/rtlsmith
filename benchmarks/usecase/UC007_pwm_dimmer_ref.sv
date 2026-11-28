module RefModule (input clk, input reset, input [7:0] duty, output pwm);
  reg [7:0] cnt;
  always @(posedge clk) cnt <= reset ? 8'd0 : cnt + 8'd1;
  assign pwm = (cnt < duty);
endmodule
