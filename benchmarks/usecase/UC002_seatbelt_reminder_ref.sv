module RefModule (input clk, input reset, input engine_on, input seatbelt_on,
                  output beep);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (reset || !(engine_on && !seatbelt_on)) cnt <= 3'd0;
    else if (cnt != 3'd4) cnt <= cnt + 3'd1;
  end
  assign beep = (cnt == 3'd4);
endmodule
