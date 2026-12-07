# body-tools: drive the radio body without the head

Python tools that stand in for the FT-7900 head on a serial port wired to the
radio body (19200 8N1). Used to map what each key does and the Set menu.

- `ft9700.py` decodes the body's 42-byte display frames, using the bit map and
  fonts in `display-state/` (one source of truth with the C++ library).
- `body.py serve PORT` is the fake head: it sends a keypad frame every 10 ms
  and logs every display change to `body.log`. Leave it running and use
  `show`, `press KEY [--hold MS]`, `dial N`, `frame HEX` and `watch`.
- With the [stm32-FT7900-interloper](https://github.com/cureton/stm32-FT7900-interloper)
  in the head-body link, `body.py serve IL-if00 --display IL-if02` takes over
  head to body for the key presses and monitors body to head for the display,
  so the real head keeps showing what happens.
- `body.py learn --hid KEY...` records the real head (on the stm32-radio-head
  adapter) while the keys are pressed in order, and stores their codes in
  `keys.json`.
- `head_clock.py` shows the local time on the head through the
  stm32-radio-head-usb adapter: hours and minutes in the big digits with a
  flashing point, seconds in the channel digits, the S-meter filling across
  each minute. Ctrl+C releases the display.
- `MANUAL_NOTES.md`: the Set menu and front-panel notes from the manual.

Safety: every frame sent has PTT (byte 2) released, and PTT keys are refused.
See MANUAL_NOTES.md for what the explorer must never do (reset/clone menu,
transmitting functions, write-action menu items).
