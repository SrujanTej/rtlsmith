module RefModule (input clk, input reset, input [3:0] req, output reg [3:0] grant);
  reg [1:0] last;
  reg [1:0] idx;
  reg found;
  integer k;
  always @(posedge clk) begin
    if (reset) begin grant <= 4'd0; last <= 2'd3; end
    else begin
      found = 0; idx = 0;
      for (k = 1; k <= 4; k = k + 1)
        if (!found && req[(last + k) % 4]) begin found = 1; idx = (last + k) % 4; end
      if (found) begin grant <= 4'd1 << idx; last <= idx; end
      else grant <= 4'd0;
    end
  end
endmodule
