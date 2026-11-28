module RefModule (input clk, input reset, input ped,
                  output red, output yellow, output green);
  localparam G = 2'd0, Y = 2'd1, R = 2'd2;
  reg [1:0] state;
  reg [2:0] t;
  always @(posedge clk) begin
    if (reset) begin state <= G; t <= 3'd0; end
    else case (state)
      G: if (t == 3'd4 || (ped && t >= 3'd1)) begin state <= Y; t <= 3'd0; end
         else t <= t + 3'd1;
      Y: if (t == 3'd1) begin state <= R; t <= 3'd0; end else t <= t + 3'd1;
      R: if (t == 3'd3) begin state <= G; t <= 3'd0; end else t <= t + 3'd1;
      default: begin state <= G; t <= 3'd0; end
    endcase
  end
  assign green = (state == G);
  assign yellow = (state == Y);
  assign red = (state == R);
endmodule
