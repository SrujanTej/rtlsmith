module RefModule (input clk, input reset, input motion, input ambient_dark,
                  output light);
  reg [2:0] timer;
  always @(posedge clk) begin
    if (reset) timer <= 3'd0;
    else if (motion && ambient_dark) timer <= 3'd7;
    else if (timer != 3'd0) timer <= timer - 3'd1;
  end
  assign light = (timer != 3'd0);
endmodule
