module RefModule (input clk, input reset, input button_raw,
                  output reg button_clean, output reg press);
  reg [1:0] cnt;
  always @(posedge clk) begin
    if (reset) begin button_clean <= 0; cnt <= 0; press <= 0; end
    else begin
      press <= 0;
      if (button_raw == button_clean) cnt <= 0;
      else if (cnt == 2'd2) begin
        button_clean <= button_raw; cnt <= 0; press <= button_raw;
      end else cnt <= cnt + 2'd1;
    end
  end
endmodule
