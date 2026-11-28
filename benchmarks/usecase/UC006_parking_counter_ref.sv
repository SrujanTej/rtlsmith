module RefModule (input clk, input reset, input car_in, input car_out,
                  output reg [3:0] count, output full, output empty);
  assign full = (count == 4'd10);
  assign empty = (count == 4'd0);
  always @(posedge clk) begin
    if (reset) count <= 4'd0;
    else if (car_in && !car_out && !full) count <= count + 4'd1;
    else if (car_out && !car_in && !empty) count <= count - 4'd1;
  end
endmodule
