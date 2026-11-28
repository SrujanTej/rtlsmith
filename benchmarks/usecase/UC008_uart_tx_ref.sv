module RefModule (input clk, input reset, input start, input [7:0] data,
                  output reg tx, output reg busy);
  localparam IDLE = 2'd0, START = 2'd1, DATA = 2'd2, STOP = 2'd3;
  reg [1:0] state, ctr;
  reg [2:0] bitn;
  reg [7:0] sh;
  always @(posedge clk) begin
    if (reset) begin state <= IDLE; tx <= 1; busy <= 0; ctr <= 0; bitn <= 0; end
    else case (state)
      IDLE: if (start) begin
              state <= START; tx <= 0; busy <= 1; sh <= data; ctr <= 0;
            end else begin tx <= 1; busy <= 0; end
      START: if (ctr == 2'd3) begin
               state <= DATA; ctr <= 0; bitn <= 0; tx <= sh[0];
             end else ctr <= ctr + 2'd1;
      DATA: if (ctr == 2'd3) begin
              ctr <= 0;
              if (bitn == 3'd7) begin state <= STOP; tx <= 1; end
              else begin bitn <= bitn + 3'd1; sh <= sh >> 1; tx <= sh[1]; end
            end else ctr <= ctr + 2'd1;
      STOP: if (ctr == 2'd3) begin state <= IDLE; busy <= 0; ctr <= 0; end
            else ctr <= ctr + 2'd1;
    endcase
  end
endmodule
