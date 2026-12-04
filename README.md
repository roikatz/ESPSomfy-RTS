# ESPSomfy-RTS (Fork) <image src="https://user-images.githubusercontent.com/47839015/218898940-3541b360-5c49-4e38-a918-392cd0408b76.png" align="right" style="width:177px;display:inline-block;float:right"></image>

A controller for Somfy RTS blinds and shades that supports up to 32 individual shades and 16 groups over 433MHz RTx protocols.  If you have IO Home Control motors this project is not for you but you can use the IO Remote protocol to connect the ESPSomfy RTS device to a disected remote.  Look in the [Wiki](https://github.com/rstrouse/ESPSomfy-RTS/wiki/Controlling-Motors-with-GPIO) for options and verify whether the solution is workable for you.

Most of the 433MHz protocols are supported to include RTS, RTW, RTV/L and 433.92MHz radio transceivers.  You can even mix and match these on the same device as long as the base frequency is tuned within the same range.  For instance, you cannot have 433.92MHz and 433.42MHz motors on the same device.

If you have bare motors you can control these with a connected relay module using a simple configuration.  So if you have a bunch of motors that don't have any radio module then I have you covered there as well.  When you are done you can use any of the supported remotes for RTS, RTW, or RTV protocols on the 433MHz range.

## What's different in this fork

This is a fork of [rstrouse/ESPSomfy-RTS](https://github.com/rstrouse/ESPSomfy-RTS).  Fork contributor: **Roi Katz** ([@roikatz](https://github.com/roikatz)).  All of the original features remain, and the saved configuration and backup formats and the default radio settings are unchanged.

| Area | What changes |
| --- | --- |
| Dimmable lights | New **Dimmable Light** type for Somfy RTS dimming receivers |
| Pairing | **Pair with My** for receivers that pair by power cycling and holding My |
| Holding a button | The controller transmits without a break, like a physical remote |
| Home page | Each device is drawn as a hand held remote, with a *Detailed* style if you prefer the rows |
| Dark mode | Light, dark or follow the device, with a sun/moon button in the header |
| Look and layout | Clearer dropdowns, fields, buttons and pop-ups, and multiple columns on tablets and desktops |
| Home Assistant | Open and close stay enabled for dimmable lights |
| Setup | One button radio preset for this fork's wiring |
| Fixes | The web server no longer freezes on a damaged web file, and a transmit power of 0 now displays |
| Updates | **GitHub Update** installs this fork's releases, and the title is marked *Fork* |
| Development | PlatformIO build and a mock device for testing without hardware |

The screenshots below are taken from the mock device with sample names.

| Remote style, light | Remote style, dark |
| :---: | :---: |
| <img src="docs/images/remote-light.png" alt="Home page with two devices drawn as remotes, light theme" width="320"> | <img src="docs/images/remote-dark.png" alt="Home page with two devices drawn as remotes, dark theme" width="320"> |

### Installing or updating to this fork
Download a backup of your configuration first.  Then, under System > Firmware, upload the firmware image and after it the application (web page) image; both are needed.  If the device comes back without your rooms or shades, for example after an interrupted upload, upload the application image again and restore the backup.  Reload the page in your browser afterwards.

### Dimmable Light
Add a shade, choose the type **Dimmable Light**, and save it.  My, Up and Down are always transmitted exactly as pressed, there is no position or favorite tracking, and you can hold a button to dim.

To pair, press **Pair Shade** and keep the method on **Pair with My (power cycle)**.  Power cycle the receiver while My is being sent: either hold **Hold My** until the receiver confirms, or tick **Keep sending until I stop**, click **Send My** once and press **Stop** after the confirmation.  Your receiver's manual gives the exact timing.

| Dimmable Light type | Pair with My |
| :---: | :---: |
| <img src="docs/images/dimmable-light.png" alt="Device editor with the Dimmable Light type selected" width="320"> | <img src="docs/images/pair-with-my.png" alt="Pairing window using Pair with My with Keep sending ticked" width="320"> |

### Holding a button
While a button of a dimmable light, or **Hold My** in the pairing window, is held, the controller repeats the frame itself instead of sending a new burst for every request from the browser.  It stops when the button is released, within a second if the page or Wi-Fi goes away, and after 30 seconds at the latest.  API clients can do the same with a `hold` value in milliseconds on `/shadeCommand` and `/repeatCommand` (at most 2000 per request, `0` to stop).

### Remote style
The home page draws each device like a hand held remote, with just up, my and down.  Choose *Detailed* under System > Options > Home page style for positions and the extra buttons.  Devices that only have a toggle or up/down buttons keep their detailed row.  The choice is remembered per browser.

### Dark mode and layout
Use the sun/moon button in the header, or System > Options > Theme to also follow the device's setting.  The choice is stored in each browser, not on the device.  Phones keep a single column in the detailed style; wider windows show devices as cards in two or three columns.

<img src="docs/images/detailed-wide.png" alt="Detailed style on a wide screen with devices shown as cards" width="720">

### Home Assistant
The [Home Assistant integration](https://github.com/rstrouse/ESPSomfy-RTS-HA) is the original one and is not changed by this fork.  For a dimmable light, open sends Up, close sends Down and stop sends My.  The light always reports a position of 50% so that both open and close stay enabled, and setting a position does nothing.  The integration shows its own manufacturer name.

### Radio preset
Radio > Transceiver > **Load My Radio Preset** fills in this fork's CC1101 wiring and tuning for an original ESP32.  Check that it matches your wiring, then press **Save Radio** to apply it.

### Updates and releases
**GitHub Update** on the device installs releases published on [roikatz/ESPSomfy-RTS](https://github.com/roikatz/ESPSomfy-RTS/releases), not the original project.  Publishing a release there builds and attaches the binaries (GitHub Actions must be enabled).  The device only reports an update when the release tag is higher than its installed version.

### Building with PlatformIO
    pio run -e esp32dev            (also esp32c3, esp32s2, esp32s3)
    pio run -e esp32dev -t buildfs

The images are written to `.pio/build/<environment>/` as `firmware.bin` and `littlefs.bin`.  To upload them from the web page, name them like `SomfyController.ino.esp32.bin` and `SomfyController.littlefs.bin`.  Back up your configuration before writing a new filesystem image.  `-t uploadfs` over USB replaces the whole filesystem, including saved shades.

### Testing without a device
    python tools/mock_device.py

Open http://localhost:8000.  The mock serves the web interface from `data/` and prints every frame that would have been transmitted (also at http://localhost:8000/mock/log).  It imitates the firmware's command routing in Python, so it does not test the C++ code or the radio.

## Why does this exist?
Most of my home is automated and one of the more annoying aspects was that there were three very expensive patio roller shades that still didn't have any type of automation attached to them.  Since they were on the patio I had to run around on the patio looking for the Telis torpedo remote any time I wanted to move the outside shades.  I have a rather large patio and the shades do a really good job at keeping the hot late afternoon sun from baking the house.  These little remotes are sneaky and they tend to hide in plain sight and often move just out of reach when you are relaxing so that you have to extract your butt from your chair.  Imagine just barking out commands at them and having them just work.

So I went searching for libraries that could automate my shades and relieve me from damning the torpedo.  I didn't just want to move them I wanted to interact with them and manage their position.  And because that Telis torpedo has been with me for so long I still wanted to be able to use that sneaky bugger as well.

The research led me to several projects that looked like they would do what I want.  Most of them however, could send commands using a CC1101 radio attached to an ESP32 but I really wanted to be able to capture information from any external remotes as well.  In the end I did not find what I wanted so this repository was born. ESPSomfy RTS is capable of not only controlling the shades but it can also manage the current position even when an old school remote is used to move the shades.

This software uses a couple of readily available hardware components.  These include an ESP32 module and a CC1101 Transceiver module.  The CC1101 is connected via SPI to the ESP32 and controlled using SmartRC-CC1101-Driver library.  All in at the start of 2023 the total cost for me was about $12us for the final components.

# ESPSomfy RTS Device Updates
If you are here looking for how to install the latest software on your device. The wiki for instructions on how to do this is located here. [Updating ESPSomfy RTS](https://github.com/rstrouse/ESPSomfy-RTS/wiki/Updating-ESPSomfy-RTS)

# Functionality
After you get this up and running you will have the ability to interact with your shades using the built-in web interface, socket interface, and MQTT.  There is also a full [Home Assistant integration](https://github.com/rstrouse/ESPSomfy-RTS-HA) that can be installed through HACS that can control your shades remotely and provide automations.

![image](https://user-images.githubusercontent.com/47839015/224559426-c81422c0-cdfe-45f9-a9c2-0c727619cdf9.png)

![image](https://github.com/rstrouse/ESPSomfy-RTS/assets/47839015/2a605e54-4487-49ba-9a7a-07e153db1c02)

* Identify each device by motor type (Awning, Shade, Shutter, Blind, or Drapery)
* Control movement using up, down, and my buttons
* Set and remove my button favorite
* Interactive positioning
* Tilt blinds
* Set blind tilt by percentage
* Control Awning Sun/Wind Sensors

## Moving a Shade
You can move the shade to the full up position by clicking the up button.  To stop the shade during travel, press the my button and the shade will stop.  To move the shade to the full down position press the down button.  At any point during the movement you can press the my button to stop the shade.

If you would like to move the shade to a favorite position.  Press the my button while the shade is at rest and the shade will move to the position set for the my button.  These are displayed under the shade name so you do not have to guess what the current favorite is set to.

To move a shade to a target percentage of closed, click or tap on the shade icon.  An interface will open that will allow you to select the position using a slider control.  Move the slider to the desired position.  When you release the slider the shade will begin to open or close to reach the desired position.  You can change this position even when the shade is moving.

![image](https://user-images.githubusercontent.com/47839015/224559596-aa98d015-ee74-41f1-a852-3018f861e354.png)


## Setting a Favorite
To set your favorite my position you can either use the ESPSomfy RTS interface or your Somfy remote.  ESPSomfy RTS listens for the long press of the my button so if you use the remote it will pick up this favorite.  However, if you previously had a favorite set before installing ESPSomfy RTS you should reset it using ESPSomfy RTS.  Somfy uses the same command to set and unset its favorites.

To set or unset a favorite long press the my button.  After a few seconds a screen like below will appear.  ESPSomfy RTS allows you to set a favorite by position, so you can drag the slider to 37% and press the `SET MY POSITION` button.  After pressing the button the shade will move to that position and jog briefly indicating that the favorite has been saved.

![image](https://user-images.githubusercontent.com/47839015/224559730-859d3f9c-177c-46c3-9fb4-1a7df2cac505.png)

To unset a favorite perform the long press on the my button to open the favorites interface.  Then move the slider to the current my position and the button will turn red and the text will change to `CLEAR MY POSITION`.  Once you press the button the shade will jog indicating that the favorite has been cleared.

![image](https://user-images.githubusercontent.com/47839015/224559837-ad28b843-49ab-468c-8b8c-1ad470775750.png)

# Getting Started
To get started you must create a radio device.  The wiki contains full instructions on how to get this up and running.  You don't need a soldering iron to make this project work. Dupont connections between the radio and the ESP32 will suffice.  However, I have also included some instructions on how to make an inconspicuous radio enclosure for a few bucks.  Here is the [Simple Hardware Guide](https://github.com/rstrouse/ESPSomfy-RTS/wiki/Simple-ESPSomfy-RTS-device)

Next you need to get the initial firmware installed onto the ESP32.  Once the firmware built and installed for your ESP32.  The firmware installation process is a matter of uploading the onboard file to your ESP32.  You will find the firmware guide in the wiki [Firmware Guide](https://github.com/rstrouse/ESPSomfy-RTS/wiki/Installing-the-Firmware)

Once you have your hardware built, the only thing left to do is connect the ESP32 to your network and begin pariing your shades.  The software guide in the wiki will walk you through pairing your shades, linking remotes, and configuring your shades.  The wiki also includes a comprehensive software guide that you can use to configure your shades.  The good news is that this process is pretty easy to follow and you can be up and running very quickly.

[Configuring ESPSomfy-RTS](https://github.com/rstrouse/ESPSomfy-RTS/wiki/Configuring-the-Software)


## Integrations
While the interface that comes with the ESPSomfy RTS is a huge improvement, the whole idea of this project is to make the shades controllable from everywhere that I want to control them.  So for that I created a couple of interfaces that you can use to bolt on your own automation.  These options are for those people that have a propeller on their hat.  They do things make red nodes (using Node-Red) or have their own web interface.

You can find the documentation for the interfaces in the [Integrations](https://github.com/rstrouse/ESPSomfy-RTS/wiki/Integrations) wiki.  Plenty of stuff there for you folks that make red nodes and stuff.
  
## Sources for this Project
I spent some time reading about a myriad of topics but in the end the primary source for this project comes from https://pushstack.wordpress.com/somfy-rts-protocol/.  The work done on pushstack regarding the protocol timing made this feasible without burning a bunch of time measuring pulses.  
  
Configuration of the Transceiver is done with the ELECHOUSE_CC1101 library which you will need to include in your project should you want to compile the code.  The one used for compiling this module can be found here. https://github.com/LSatan/SmartRC-CC1101-Driver-Lib
