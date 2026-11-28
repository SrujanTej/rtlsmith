module RefModule (input clk, input reset, input [3:0] key, input key_valid,
                  output reg unlocked, output reg alarm);
  reg [1:0] stage;   // number of correct digits so far
  reg [1:0] fails;
  always @(posedge clk) begin
    if (reset) begin stage <= 0; fails <= 0; unlocked <= 0; alarm <= 0; end
    else begin
      unlocked <= 0;
      if (key_valid && !alarm) begin
        if (stage == 2'd0) begin
          if (key == 4'd3) stage <= 2'd1;
          else begin fails <= fails + 2'd1; if (fails == 2'd2) alarm <= 1; end
        end else if ((stage == 2'd1 && key == 4'd1) || (stage == 2'd2 && key == 4'd4)) begin
          if (stage == 2'd2) begin stage <= 0; unlocked <= 1; fails <= 0; end
          else stage <= 2'd2;
        end else begin
          stage <= (key == 4'd3) ? 2'd1 : 2'd0;
          fails <= fails + 2'd1; if (fails == 2'd2) alarm <= 1;
        end
      end
    end
  end
endmodule
