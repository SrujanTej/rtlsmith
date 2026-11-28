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
