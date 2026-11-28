module RefModule (input clk, input reset, input nickel, input dime,
                  output reg dispense, output reg change, output reg [4:0] credit);
  wire [4:0] total = credit + (dime ? 5'd10 : nickel ? 5'd5 : 5'd0);
  always @(posedge clk) begin
    if (reset) begin dispense <= 0; change <= 0; credit <= 0; end
    else begin
      dispense <= 0; change <= 0;
      if (dime || nickel) begin
        if (total >= 5'd15) begin
          dispense <= 1; change <= (total == 5'd20); credit <= 0;
        end else credit <= total;
      end
    end
  end
endmodule
