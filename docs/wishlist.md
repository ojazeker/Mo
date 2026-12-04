# Wishlist

Everything I (probably) want to add in the near future.

## Lifecounter

To avoid switching between windows, 2-4 player support.
Somthing akin to a stripped down version of 'MTG Life Counter: Lotus', with less features and in their own window.

## Favorites <3

The ability to tag tokens and cards as 'favorites' for easy lookup for your most played decks.

## Text print

A simple textfield to print some words.

## Per-device hardware configuration

- Support named, gitignored device profiles on the deployment machine for
  configuring multiple Pis (hostname, SSH user, switch GPIO and LED GPIO).
- Use BCM GPIO numbering and preserve the current defaults (switch 14, LED 15).
- Install hardware settings in `/etc/mo/hardware.conf` on each Pi, outside
  the app checkout so ordinary deployments preserve them.
- Keep hardware configuration separate from routine app deployment, with
  explicit device selection for both operations.
- Give each Pi a unique hostname and keep passwords out of device profiles.
- Have the installer and boot-time network switch use the same settings;
  disable UART only when required by the selected pins. Reboot after changes.