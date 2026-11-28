"""UseCaseBench: real-world, use-case style RTL problems.

VerilogEval mostly asks textbook questions ("implement a 4-bit shift
register"). These problems are phrased the way an engineer describes a
product requirement ("beep if the driver hasn't buckled up"), which is the
skill this project targets. Each problem has a reference design, a generated
self-checking testbench, and `mutants`: plausible bugs (as (old, new) edits to
the reference) that the testbench must catch. `build_usecase.py` verifies both.
"""
from tbgen import Port as P, TBSpec

PROBLEMS = []


def problem(name, story, spec, ref, mutants):
    PROBLEMS.append(dict(name=name, story=story.strip("\n"), spec=spec,
                         ref=ref.strip("\n") + "\n", mutants=mutants))


# 1 ---------------------------------------------------------------------------
problem("car_chime", """
Design the warning chime controller for a car's dashboard. The chime
must sound (chime = 1) in any of these situations:
  - the engine is running and the driver's seatbelt is not fastened;
  - the engine is running and any door or the trunk is open;
  - the engine is off, a door is open and the headlights are still on;
  - the engine is off, a door is open and the key is still in the ignition.
Separately, door_led must be on whenever any door or the trunk is open,
regardless of the engine. The design is purely combinational.
""", TBSpec(
    inputs=[P("engine_on"), P("seatbelt_on"), P("door_open"), P("trunk_open"),
            P("headlights_on"), P("key_in")],
    outputs=[P("chime"), P("door_led")], cycles=300), """
module RefModule (
  input engine_on, input seatbelt_on, input door_open, input trunk_open,
  input headlights_on, input key_in,
  output chime, output door_led
);
  assign door_led = door_open | trunk_open;
  assign chime = (engine_on & ~seatbelt_on) |
                 (engine_on & (door_open | trunk_open)) |
                 (~engine_on & door_open & headlights_on) |
                 (~engine_on & door_open & key_in);
endmodule
""", [("(~engine_on & door_open & key_in)", "(~engine_on & (door_open | trunk_open) & key_in)"),
      ("(engine_on & (door_open | trunk_open))", "(engine_on & door_open)")])

# 2 ---------------------------------------------------------------------------
problem("seatbelt_reminder", """
A seatbelt reminder should not beep the instant the engine starts. Build a
synchronous circuit (active-high synchronous reset) with a beep output that
goes high once the condition "engine_on is 1 and seatbelt_on is 0" has been
true on 4 consecutive rising clock edges, and stays high while the
condition remains true. As soon as the condition is false on a rising edge,
beep must go low on that edge and the 4-edge count starts over. beep is 0
after reset.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("engine_on", p=0.85), P("seatbelt_on", p=0.25)],
    outputs=[P("beep")], cycles=600), """
module RefModule (input clk, input reset, input engine_on, input seatbelt_on,
                  output beep);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (reset || !(engine_on && !seatbelt_on)) cnt <= 3'd0;
    else if (cnt != 3'd4) cnt <= cnt + 3'd1;
  end
  assign beep = (cnt == 3'd4);
endmodule
""", [("cnt == 3'd4);", "cnt >= 3'd3);"),
      ("if (reset || !(engine_on && !seatbelt_on))", "if (reset)")])

# 3 ---------------------------------------------------------------------------
problem("traffic_light", """
Control a traffic light at a pedestrian crossing. Outputs red, yellow and
green are one-hot (exactly one is 1). Use a synchronous, active-high reset
that puts the light in GREEN. Let "time in state" be the number of rising
edges since the state was entered (0 on the first cycle in a state).
  - GREEN: go to YELLOW when the time in state reaches 4, or earlier if the
    pedestrian button ped is 1 and the time in state is at least 1.
  - YELLOW: go to RED when the time in state reaches 1 (yellow lasts 2 cycles).
  - RED: go to GREEN when the time in state reaches 3 (red lasts 4 cycles).
Transitions happen on the rising edge at which the condition holds; ped is
ignored outside GREEN.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("ped", p=0.15)],
    outputs=[P("red"), P("yellow"), P("green")], cycles=800), """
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
""", [("(ped && t >= 3'd1)", "ped"), ("R: if (t == 3'd3)", "R: if (t == 3'd4)")])

# 4 ---------------------------------------------------------------------------
problem("vending_machine", """
Build the controller of a vending machine that sells one item for 15 cents
and accepts nickels (5 cents) and dimes (10 cents). Each clock cycle at most
one coin pulse is processed: nickel or dime is 1 for one cycle when a coin
is inserted (if both are 1 in the same cycle, count only the dime). The
machine keeps the inserted amount in credit (in cents). On the rising edge
where a coin brings the total to 15 cents or more, the machine sets dispense
to 1 for exactly that next cycle, sets change to 1 for that cycle if the total
was 20 cents (one nickel is returned), and resets credit to 0. All outputs
are registered; synchronous active-high reset clears everything.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("nickel", p=0.3), P("dime", p=0.25)],
    outputs=[P("dispense"), P("change"), P("credit", 5)], cycles=600), """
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
""", [("(dime ? 5'd10 : nickel ? 5'd5 : 5'd0)", "(nickel ? 5'd5 : dime ? 5'd10 : 5'd0)"),
      ("dispense <= 0; change <= 0;\n      if", "change <= 0;\n      if")])

# 5 ---------------------------------------------------------------------------
problem("button_debouncer", """
Mechanical push buttons bounce. Build a debouncer with a clean output
button_clean (0 after reset) that only changes after the raw input
button_raw has differed from button_clean on 3 consecutive rising clock
edges; on the third such edge, button_clean takes the raw value. Any edge
where button_raw equals button_clean restarts the count. Also produce
press, a registered one-cycle pulse that is 1 in the cycle right after
button_clean changes from 0 to 1. Synchronous active-high reset.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("button_raw", p=0.5, change=0.35)],
    outputs=[P("button_clean"), P("press")], cycles=800), """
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
""", [("cnt == 2'd2", "cnt == 2'd1"), ("press <= button_raw;", "press <= 1'b1;")])

# 6 ---------------------------------------------------------------------------
problem("parking_counter", """
A parking garage has 10 spaces and two sensors that pulse for one cycle:
car_in when a car enters and car_out when a car leaves. Keep the number of
parked cars in count (0..10, synchronous active-high reset to 0). On each
rising edge: if only car_in is 1 and the garage is not full, increment; if
only car_out is 1 and the garage is not empty, decrement; if both are 1,
count is unchanged. full is 1 when count is 10 and empty is 1 when count is
0 (both combinational from count).
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("car_in", p=0.45), P("car_out", p=0.3)],
    outputs=[P("count", 4), P("full"), P("empty")], cycles=800, reset_p=0.005), """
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
""", [("&& !full)", ")"), ("car_in && !car_out &&", "car_in &&")])

# 7 ---------------------------------------------------------------------------
problem("pwm_dimmer", """
An LED dimmer uses pulse-width modulation. An 8-bit counter starts at 0 on
reset (synchronous, active-high) and increments every clock cycle, wrapping
from 255 to 0. The output pwm is 1 whenever the current counter value is
less than the 8-bit brightness input duty (so duty = 0 is always off).
pwm is combinational from the counter and duty.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("duty", 8, change=0.01)],
    outputs=[P("pwm")], cycles=3000, reset_p=0.001), """
module RefModule (input clk, input reset, input [7:0] duty, output pwm);
  reg [7:0] cnt;
  always @(posedge clk) cnt <= reset ? 8'd0 : cnt + 8'd1;
  assign pwm = (cnt < duty);
endmodule
""", [("(cnt < duty)", "(cnt <= duty)")])

# 8 ---------------------------------------------------------------------------
problem("uart_tx", """
Implement a UART transmitter (8 data bits, no parity, 1 stop bit) where
every bit lasts exactly 4 clock cycles. The serial output tx is 1 when idle.
When the transmitter is idle and start is 1 on a rising edge, it captures
data and, on that same edge, sets busy to 1 and drives tx low for the start
bit. Then it sends data[0] first through data[7], each for 4 cycles, then a
stop bit (tx = 1) for 4 cycles. On the edge that ends the 4th cycle of the
stop bit, busy returns to 0 and the transmitter is idle again (it can accept
a new start on the following edge). start is ignored while busy. tx and busy
are registered. Synchronous active-high reset makes it idle.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("start", p=0.08), P("data", 8)],
    outputs=[P("tx"), P("busy")], cycles=1500, reset_p=0.002), """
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
""", [("tx <= sh[1];", "tx <= sh[0];"), ("STOP: if (ctr == 2'd3)", "STOP: if (ctr == 2'd2)")])

# 9 ---------------------------------------------------------------------------
problem("door_lock", """
A keypad door lock opens with the code 3-1-4. key (4 bits) is the digit and
key_valid is 1 for one cycle per key press; cycles with key_valid = 0 are
ignored. Track progress through the code: a correct next digit advances; a
wrong digit counts as a failed attempt and returns to the beginning, except
that a wrong digit equal to 3 is taken as the first digit of a new attempt
(it still counts as a failed attempt if it was entered at the second or third
position). When the final 4 is entered, unlocked is 1 for exactly one cycle
(registered) and the failure count clears. After 3 failed attempts since the
last success or reset, alarm becomes 1 and stays 1 until reset, and all key
presses are ignored while alarm is 1. A 3 entered as the first digit is never
a failure. Synchronous active-high reset.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("key", 4, values=[3, 1, 4, 7, 0], weights=[3, 3, 3, 1, 1]),
            P("key_valid", p=0.6)],
    outputs=[P("unlocked"), P("alarm")], cycles=1500, reset_p=0.02,
    directed=[{"reset": 1}, {"reset": 0, "key_valid": 0},
              {"key": 3, "key_valid": 1}, {"key": 1}, {"key": 4}, {"key_valid": 0},
              {"key": 3, "key_valid": 1}, {"key": 3}, {"key": 1}, {"key": 4},
              {"key": 9}, {"key": 9}, {"key": 9}, {"key": 3}, {"key": 1}, {"key": 4},
              {"key_valid": 0}]), """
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
""", [("stage <= (key == 4'd3) ? 2'd1 : 2'd0;", "stage <= 2'd0;"),
      ("unlocked <= 1; fails <= 0;", "unlocked <= 1;"),
      ("if (key_valid && !alarm)", "if (key_valid)")])

# 10 --------------------------------------------------------------------------
problem("thermostat", """
A room heater thermostat compares the measured temperature temp with the
setpoint (both 8-bit unsigned; setpoint is always between 2 and 253). To
avoid rapid switching it uses a hysteresis band of 2: on each rising edge
the registered output heater turns on if temp < setpoint - 2, turns off if
temp > setpoint + 2, and otherwise keeps its value. Synchronous active-high
reset turns the heater off.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("temp", 8, lo=93, hi=117, change=0.4),
            P("setpoint", 8, lo=100, hi=110, change=0.02)],
    outputs=[P("heater")], cycles=1000), """
module RefModule (input clk, input reset, input [7:0] temp, input [7:0] setpoint,
                  output reg heater);
  always @(posedge clk) begin
    if (reset) heater <= 0;
    else if (temp < setpoint - 8'd2) heater <= 1;
    else if (temp > setpoint + 8'd2) heater <= 0;
  end
endmodule
""", [("temp < setpoint - 8'd2", "temp <= setpoint - 8'd2"),
      ("else if (temp > setpoint + 8'd2) heater <= 0;", "else heater <= 0;")])

# 11 --------------------------------------------------------------------------
problem("sync_fifo", """
Build an 8-entry, 8-bit-wide synchronous FIFO for buffering sensor bytes.
On each rising edge, a write (wr_en = 1) stores din if the FIFO is not full,
and a read (rd_en = 1) removes the oldest entry if the FIFO is not empty;
both may happen in the same cycle (full/empty are judged before the edge).
dout always shows the oldest stored entry (first-word fall-through); its
value does not matter while the FIFO is empty. count is the number of stored
entries (0..8), full is 1 when count is 8, empty is 1 when count is 0.
Synchronous active-high reset empties the FIFO.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("wr_en", p=0.55), P("din", 8), P("rd_en", p=0.45)],
    outputs=[P("dout", 8, when="!empty_ref"), P("count", 4), P("full"), P("empty")],
    cycles=1500, reset_p=0.003), """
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
""", [("wire do_wr = wr_en && !full;", "wire do_wr = wr_en;"),
      ("- (do_rd ? 4'd1 : 4'd0)", "- (rd_en ? 4'd1 : 4'd0)")])

# 12 --------------------------------------------------------------------------
problem("round_robin_arbiter", """
Four devices share a bus. Each raises its bit of req (4 bits) to ask for
access. Build a round-robin arbiter with a registered one-hot grant (4 bits).
On each rising edge, grant becomes the one-hot code of the first requesting
device found when searching upward (wrapping around 3 -> 0) starting from
the device just after the one most recently granted; if no device requests,
grant becomes 0 and the "most recently granted" device is unchanged. After
the synchronous active-high reset, grant is 0 and the search starts at
device 0.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("req", 4)],
    outputs=[P("grant", 4)], cycles=1000), """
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
""", [("last <= idx; end", "end"), ("for (k = 1; k <= 4;", "for (k = 0; k < 4;")])

# 13 --------------------------------------------------------------------------
problem("motion_light", """
A corridor light turns on automatically. If motion is 1 while ambient_dark
is 1 on a rising edge, the light must stay on for that cycle and the next 6
cycles after it (7 cycles in total), and any further qualifying motion
restarts this 7-cycle period. Motion during daylight (ambient_dark = 0) does
nothing, but does not switch off a light that is already on. light is 0
after the synchronous active-high reset.
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("motion", p=0.08), P("ambient_dark", p=0.7, change=0.05)],
    outputs=[P("light")], cycles=1000), """
module RefModule (input clk, input reset, input motion, input ambient_dark,
                  output light);
  reg [2:0] timer;
  always @(posedge clk) begin
    if (reset) timer <= 3'd0;
    else if (motion && ambient_dark) timer <= 3'd7;
    else if (timer != 3'd0) timer <= timer - 3'd1;
  end
  assign light = (timer != 3'd0);
endmodule
""", [("timer <= 3'd7;", "timer <= 3'd6;"), ("else if (motion && ambient_dark)", "else if (motion)")])

# 14 --------------------------------------------------------------------------
problem("mini_alu", """
Design the combinational ALU of a tiny 8-bit microcontroller. Inputs a, b
(8 bits) and op (3 bits); outputs y (8 bits), carry and zero.
  op=000: y = a + b, carry = carry out of the addition
  op=001: y = a - b, carry = 1 if a < b (borrow), else 0
  op=010: y = a & b      op=011: y = a | b
  op=100: y = a ^ b      op=101: y = ~a
  op=110: y = a << 1, carry = a[7]
  op=111: y = a >> 1 (logical), carry = a[0]
carry is 0 for ops 010-101. zero is 1 when y is 0.
""", TBSpec(
    inputs=[P("a", 8), P("b", 8, values=[0, 1, 255, 128, 37, 200], weights=[1, 1, 1, 1, 1, 1]),
            P("op", 3)],
    outputs=[P("y", 8), P("carry"), P("zero")], cycles=600), """
module RefModule (input [7:0] a, input [7:0] b, input [2:0] op,
                  output reg [7:0] y, output reg carry, output zero);
  always @(*) begin
    carry = 1'b0;
    case (op)
      3'b000: {carry, y} = {1'b0, a} + {1'b0, b};
      3'b001: begin y = a - b; carry = (a < b); end
      3'b010: y = a & b;
      3'b011: y = a | b;
      3'b100: y = a ^ b;
      3'b101: y = ~a;
      3'b110: begin y = a << 1; carry = a[7]; end
      default: begin y = a >> 1; carry = a[0]; end
    endcase
  end
  assign zero = (y == 8'd0);
endmodule
""", [("carry = (a < b);", "carry = (a > b);"), ("carry = a[0];", "carry = 1'b0;")])

# 15 --------------------------------------------------------------------------
problem("gray_counter", """
A rotary position encoder interface needs a 4-bit Gray-code counter. An
internal binary count starts at 0 on synchronous active-high reset and
increments (wrapping 15 -> 0) on each rising edge where enable is 1. The
output gray is the Gray code of the current binary count
(gray = count ^ (count >> 1)).
""", TBSpec(
    inputs=[P("clk"), P("reset"), P("enable", p=0.7)],
    outputs=[P("gray", 4)], cycles=500), """
module RefModule (input clk, input reset, input enable, output [3:0] gray);
  reg [3:0] cnt;
  always @(posedge clk) begin
    if (reset) cnt <= 4'd0;
    else if (enable) cnt <= cnt + 4'd1;
  end
  assign gray = cnt ^ (cnt >> 1);
endmodule
""", [("cnt ^ (cnt >> 1)", "cnt ^ (cnt << 1)")])
