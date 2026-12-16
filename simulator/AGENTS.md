# AlphaPrism Simulator

Independent browser preview of the AlphaPrism Mods tab on a Sony α7 III. Follow the [AlphaPrism repository standards v1](https://github.com/AlphaPrism-dev/.github/tree/main/standards).

Permanent local URL http://127.0.0.1:8743/AlphaPrism/

In the Time Lapse Overdrive workspace, use the parent Start-Camera.command to serve both projects. For a standalone checkout, use python serve.py. Keep port 8743 fixed. Never run both servers on the same port.

The browser UI is in web/. The build and catalog adapters are in tools/. Run `python build.py` after installing requirements.txt. Use `python build.py --offline` when the upstream cache is populated. Run the unit, native and browser checks in README.md before publication. Tests use local inputs with a loopback web server and never need a camera.

Keep official mods as upstream build inputs. Avoid custom copies of app logic and Sony firmware. Keep simulation limits and evidence outside the camera LCD. Never commit .work/ or dist/.
