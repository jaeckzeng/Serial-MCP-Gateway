# Third-party components · internal test build

SerialLoom 0.5.2 (MIT) is compiled as the virtual CDC host. Its complete license accompanies this build. usbip-win2 0.9.8.1 (BSD-2-Clause) is fetched from the upstream publisher during installation. It is not embedded or modified. See the upstream installer for its terms and notices.

The service uses CPython, pywin32, pySerial, the MCP Python SDK and Uvicorn. The management app uses Tk. PyInstaller creates the frozen distributions. This engineering build has not completed the full transitive dependency notice and redistribution review. Do not redistribute as a public release.
