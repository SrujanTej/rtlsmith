module RefModule (input clk, input reset, input wr_en, input [7:0] din, input rd_en,
                  output [7:0] dout, output reg [3:0] count, output full, output empty);
  reg [7:0] mem [0:7];
  reg [2:0] wp, rp;
  wire do_wr = wr_en && !full;
  wire do_rd = rd_en && !empty;
  assign full = (count == 4'd8);
  assign empty = (count == 4'd0);
  assign dout = mem[rp];
  always @(posedge clk) begin
    if (reset) begin wp <= 0; rp <= 0; count <= 0; end
    else begin
      if (do_wr) begin mem[wp] <= din; wp <= wp + 3'd1; end
      if (do_rd) rp <= rp + 3'd1;
      count <= count + (do_wr ? 4'd1 : 4'd0) - (do_rd ? 4'd1 : 4'd0);
    end
  end
endmodule
