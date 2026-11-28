module RefModule (input clk, input reset, input [7:0] temp, input [7:0] setpoint,
                  output reg heater);
  always @(posedge clk) begin
    if (reset) heater <= 0;
    else if (temp < setpoint - 8'd2) heater <= 1;
    else if (temp > setpoint + 8'd2) heater <= 0;
  end
endmodule
