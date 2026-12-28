QE Input Generator — Complete Installation and Usage Guide
A beginner-friendly guide for installing and using the Python-based Quantum ESPRESSO (QE) input generator on Windows, macOS, Linux, personal computers, laptops, university clusters, and supercomputers, including NAISS Arrhenius.
1. Introduction
The QE Input Generator is a Python tool that automatically generates Quantum ESPRESSO input files from crystallographic information files (.cif).

Instead of manually preparing a Quantum ESPRESSO input file, you can provide a CIF structure and let the generator create the input file.

For example:
qe-input laaln.cif


The generator can create input files for supported calculation types, including:
- SCF — Self-Consistent Field
- NSCF — Non-Self-Consistent Field
- Bands — Electronic band structure
- Relax — Structural relaxation
- MD — Molecular dynamics
- VC-relax — Variable-cell structural relaxation
- VC-MD — Variable-cell molecular dynamics
Check the available options using:
qe-input --help


Important: This Python program generates input files. It does not execute Quantum ESPRESSO calculations. You must install or have access to Quantum ESPRESSO separately to run the calculations.
2. Requirements
You need:
1. Python 3.10 or newer (use a compatible version supported by your installed dependencies).
2. Internet access for installing Python packages.
3. The QE Input Generator Python script.
4. A CIF structure file.
5. Quantum ESPRESSO pseudopotential files (.UPF).
6. Quantum ESPRESSO installed or available through your institution's HPC system if you want to run calculations.
The generator uses the following Python packages:
- pymatgen
- spglib
These packages will be installed using pip.
PART I — INSTALLATION ON PERSONAL COMPUTERS AND LAPTOPS
3. Windows installation (using WSL2 and Ubuntu)
The recommended method for Windows users is to use Windows Subsystem for Linux (WSL2) with Ubuntu.

This provides a Linux environment that is suitable for Python scientific tools and Quantum ESPRESSO.
Step 1. Install WSL2
Open PowerShell as Administrator.

Run:
wsl --install


Restart your computer if requested.

Open Ubuntu from the Windows Start menu and create your Linux username and password.
Step 2. Update Ubuntu
Inside the Ubuntu terminal, run:
sudo apt update
sudo apt upgrade -y


Step 3. Install Python and required system packages
sudo apt install python3 python3-pip python3-venv git -y


Check your Python installation:
python3 --version


Step 4. Create an installation directory
mkdir -p ~/qe-input-generator
cd ~/qe-input-generator


Download or copy the generator script into this directory.

The script should be named:
qe_master_input.py


Step 5. Create a Python virtual environment
python3 -m venv qe-env


Activate it:
source qe-env/bin/activate


Step 6. Install the required Python packages
python -m pip install --upgrade pip
python -m pip install pymatgen spglib


Step 7. Test the generator
Run:
python qe_master_input.py --help


If the help information appears, the Python environment is ready.
Step 8. Create a convenient command
Create a directory for executable commands:
mkdir -p ~/bin


Create a launcher:
nano ~/bin/qe-input


Paste:
#!/usr/bin/env bash

SCRIPT="$HOME/qe-input-generator/qe_master_input.py"
PYTHON="$HOME/qe-input-generator/qe-env/bin/python"

exec "$PYTHON" "$SCRIPT" \
    --engine qe \
    --calc scf \
    --pseudo-dir . \
    --outdir . \
    "$@"


Save the file.

Make it executable:
chmod +x ~/bin/qe-input


Step 9. Add the launcher permanently to PATH
Open your Bash configuration:
nano ~/.bashrc


Add these lines at the bottom:
# Quantum ESPRESSO Input Generator
export PATH="$HOME/bin:$PATH"


Save and close the file.

Apply the changes:
source ~/.bashrc


Check that the command works:
which qe-input


Test:
qe-input --help


You can now use qe-input from any directory in your Ubuntu terminal.
Step 10. Run the generator
Go to the directory containing your CIF file:
cd /path/to/your/calculation


Run:
qe-input laaln.cif


The generated input file will be placed in the output directory specified by the generator.
4. macOS installation
These instructions apply to both Intel-based Macs and Apple Silicon Macs (M1, M2, M3, M4 and newer).
Step 1. Install Homebrew
Open Terminal.

If Homebrew is not installed, run:
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"


Follow the instructions shown by the installer.
Step 2. Install Python
brew install python


Check:
python3 --version


Step 3. Create an installation directory
mkdir -p ~/qe-input-generator
cd ~/qe-input-generator


Copy or download:
qe_master_input.py


into this directory.
Step 4. Create a virtual environment
python3 -m venv qe-env


Activate it:
source qe-env/bin/activate


Step 5. Install dependencies
python -m pip install --upgrade pip
python -m pip install pymatgen spglib


Step 6. Test the generator
python qe_master_input.py --help


Step 7. Create the launcher
mkdir -p ~/bin
nano ~/bin/qe-input


Paste:
#!/usr/bin/env bash

SCRIPT="$HOME/qe-input-generator/qe_master_input.py"
PYTHON="$HOME/qe-input-generator/qe-env/bin/python"

exec "$PYTHON" "$SCRIPT" \
    --engine qe \
    --calc scf \
    --pseudo-dir . \
    --outdir . \
    "$@"


Save and close.

Make executable:
chmod +x ~/bin/qe-input


Step 8. Add the command to PATH
For the default Zsh shell, open:
nano ~/.zshrc


Add:
# Quantum ESPRESSO Input Generator
export PATH="$HOME/bin:$PATH"


Save and apply:
source ~/.zshrc


Check:
which qe-input
qe-input --help


Step 9. Generate an input file
cd /path/to/your/calculation
qe-input laaln.cif


You can now use the command from any terminal session.
5. Linux installation (Ubuntu, Debian, Fedora and other distributions)
The following example uses Ubuntu or Debian.
Step 1. Install Python
sudo apt update
sudo apt install python3 python3-pip python3-venv git -y


Check:
python3 --version


For Fedora, use:
sudo dnf install python3 python3-pip git


Step 2. Create the installation directory
mkdir -p ~/qe-input-generator
cd ~/qe-input-generator


Copy the generator script into this directory:
qe_master_input.py


Step 3. Create a virtual environment
python3 -m venv qe-env


Activate:
source qe-env/bin/activate


Step 4. Install dependencies
python -m pip install --upgrade pip
python -m pip install pymatgen spglib


Step 5. Test the generator
python qe_master_input.py --help


Step 6. Create the launcher
mkdir -p ~/bin
nano ~/bin/qe-input


Paste:
#!/usr/bin/env bash

SCRIPT="$HOME/qe-input-generator/qe_master_input.py"
PYTHON="$HOME/qe-input-generator/qe-env/bin/python"

exec "$PYTHON" "$SCRIPT" \
    --engine qe \
    --calc scf \
    --pseudo-dir . \
    --outdir . \
    "$@"


Save and close.

Make executable:
chmod +x ~/bin/qe-input


Step 7. Configure PATH permanently
Open:
nano ~/.bashrc


Add:
# Quantum ESPRESSO Input Generator
export PATH="$HOME/bin:$PATH"


Save and apply:
source ~/.bashrc


Check:
which qe-input
qe-input --help


Step 8. Run the generator
qe-input laaln.cif


You can now use the command from any directory.
PART II — INSTALLATION ON SUPERCOMPUTERS AND HPC CLUSTERS
6. General HPC installation
These instructions are for Linux-based supercomputers and university HPC clusters.

Many HPC systems use environment modules to provide Python, compilers and scientific software.

The installation procedure is similar across many HPC systems, but module names and job schedulers differ.
Step 1. Connect to the supercomputer
Connect using SSH:
ssh username@cluster-address


Replace username and cluster-address with the details provided by your HPC administrator.
Step 2. Check available modules
module avail


Look for a suitable Python module.

Load Python:
module load Python


The exact module name depends on your HPC system.

Check:
python --version


Step 3. Create an installation directory
Use your personal storage directory.

For example:
mkdir -p ~/software/qe-input-generator
cd ~/software/qe-input-generator


Copy the generator script into this directory:
qe_master_input.py


Step 4. Create a Python virtual environment
python -m venv qe-env


Activate:
source qe-env/bin/activate


Step 5. Install Python dependencies
python -m pip install --upgrade pip
python -m pip install pymatgen spglib


If your HPC system does not allow internet access from compute nodes, perform the installation on a login node if permitted, or follow your HPC administrator's instructions for offline package installation.
Step 6. Create a launcher directory
mkdir -p ~/bin


Create the launcher:
nano ~/bin/qe-input


Paste:
#!/usr/bin/env bash

SCRIPT="$HOME/software/qe-input-generator/qe_master_input.py"
PYTHON="$HOME/software/qe-input-generator/qe-env/bin/python"

exec "$PYTHON" "$SCRIPT" \
    --engine qe \
    --calc scf \
    --pseudo-dir . \
    --outdir . \
    "$@"


Save and close.

Make executable:
chmod +x ~/bin/qe-input


Step 7. Add the launcher to PATH permanently
Open:
nano ~/.bashrc


Add:
# Quantum ESPRESSO Input Generator
export PATH="$HOME/bin:$PATH"


Save and apply:
source ~/.bashrc


Check:
which qe-input
qe-input --help


Step 8. Generate QE input files
Go to your calculation directory:
cd /path/to/calculation


Run:
qe-input laaln.cif


The generator will create the input file.
Important HPC note
The Python generator and Quantum ESPRESSO are separate programs.

You do not necessarily need to load the Quantum ESPRESSO module just to generate input files.

Load the Quantum ESPRESSO module when you are ready to run calculations.

The command for running QE depends on the HPC system, available MPI configuration and scheduler. Always follow the cluster's official documentation.
PART III — NAISS ARRHENIUS INSTALLATION
7. Installing the QE Input Generator on Arrhenius
This section is specifically for users of the NAISS Arrhenius supercomputer.

Each user should install the generator in their own personal storage directory.

The following example uses a personal directory:
/nobackup/proj/disk/snic2022-22-1230/personal/USERNAME/


Replace USERNAME with your own personal directory name.

Do not copy this example path blindly if your storage location is different.
Step 1. Log in to Arrhenius
Connect through SSH using your Arrhenius account.
Step 2. Load the Python module
Check available modules:
module avail Python


For the module used in the example setup:
module load Python/3.13.5-bundle-SciPy-2025.07-mpi4py-4.1.0-gcc-2025b-mpich-eb


Module versions can change. If this module is unavailable, check the current available modules and Arrhenius documentation.
Step 3. Create your installation directories
Set your personal software directory:
export SOFTWARE=/nobackup/proj/disk/snic2022-22-1230/personal/USERNAME/software


Create the required directories:
mkdir -p "$SOFTWARE/python"
mkdir -p "$SOFTWARE/scripts"
mkdir -p "$SOFTWARE/bin"


Step 4. Create a Python virtual environment
python -m venv "$SOFTWARE/python/qe-python-env"


Activate:
source "$SOFTWARE/python/qe-python-env/bin/activate"


Step 5. Upgrade pip and install dependencies
python -m pip install --upgrade pip


Install:
python -m pip install pymatgen spglib


Check the installation:
python -c "import pymatgen; import spglib; print('Dependencies installed successfully')"


Step 6. Copy the generator script
Copy qe_master_input.py into your software directory.

For example, if the script is in your current directory:
cp qe_master_input.py "$SOFTWARE/"


Check:
ls "$SOFTWARE/"


You should see:
qe_master_input.py
python/
scripts/
bin/


Step 7. Create the Arrhenius launcher
Create:
nano "$SOFTWARE/bin/qe-input"


Paste the following:
#!/usr/bin/env bash

SOFTWARE=/nobackup/proj/disk/snic2022-22-1230/personal/USERNAME/software

exec "$SOFTWARE/python/qe-python-env/bin/python" \
    "$SOFTWARE/qe_master_input.py" \
    --engine qe \
    --calc scf \
    --pseudo-dir . \
    --outdir . \
    "$@"


Replace USERNAME with your own personal directory name.

Save and close the file.

Make the launcher executable:
chmod +x "$SOFTWARE/bin/qe-input"


Step 8. Add the installation path permanently to .bashrc
This is an important step.

Without configuring PATH, you may get:
qe-input: command not found


Open your Bash configuration file:
nano ~/.bashrc


Add the following lines at the bottom:
# Quantum ESPRESSO Input Generator

export SOFTWARE=/nobackup/proj/disk/snic2022-22-1230/personal/USERNAME/software

if [[ ":$PATH:" != *":$SOFTWARE/bin:"* ]]; then
    export PATH="$SOFTWARE/bin:$PATH"
fi


Replace USERNAME with your own personal directory name.

Save the file.

Apply the configuration:
source ~/.bashrc


Step 9. Check that the command is available
Run:
which qe-input


It should display a path similar to:
/nobackup/proj/disk/snic2022-22-1230/personal/USERNAME/software/bin/qe-input


Test the command:
qe-input --help


If the help information appears, the installation is successful.

**Important:** Each Arrhenius user must configure their own personal installation and their own `~/.bashrc`. This makes the command available in all of that user's Bash terminals, not in every other user's account.
Step 10. Using the generator in future Arrhenius sessions
After the installation, you do not need to activate the Python virtual environment manually.

For a new terminal session, load the Python module:
module load Python/3.13.5-bundle-SciPy-2025.07-mpi4py-4.1.0-gcc-2025b-mpich-eb


Your .bashrc should automatically make qe-input available.

Check:
which qe-input


Go to your calculation directory:
cd /path/to/your/calculation


Run:
qe-input laaln.cif


You can also specify a pseudopotential directory:
qe-input laaln.cif --pseudo-dir ./pseudo


You do not need to reinstall the generator every time you log in.
Step 11. Load Quantum ESPRESSO when running calculations
When you are ready to execute a calculation, load the Quantum ESPRESSO module.

For the example Arrhenius setup:
module load QuantumESPRESSO/7.6-gcc-2026.03-mpich-eb


Check available QE modules if this version is unavailable:
module avail QuantumESPRESSO


Check that the executable is available:
which pw.x


You can now prepare your QE calculation using the cluster's recommended job scheduler and MPI instructions.

Important: Do not assume that mpirun, srun or a particular scheduler command is correct for every cluster. Follow the current Arrhenius documentation for submitting jobs.
PART IV — USING THE GENERATOR
8. Preparing your calculation directory
A typical calculation directory could look like this:
my-calculation/
│
├── laaln.cif
│
├── pseudo/
│   ├── La.UPF
│   ├── Al.UPF
│   └── N.UPF
│
└── scf.in


The names of the pseudopotential files are examples. Use the actual files you have downloaded.

The generator needs to locate suitable pseudopotentials for the elements in your CIF structure.
Step 1. Enter your calculation directory
cd my-calculation


Step 2. Run the generator
qe-input laaln.cif


Step 3. Specify the pseudopotential directory
If your UPF files are inside a directory named pseudo, use:
qe-input laaln.cif --pseudo-dir ./pseudo


Step 4. Specify a different output directory
If supported by the installed script:
qe-input laaln.cif --outdir ./results


Check the available command-line arguments:
qe-input --help


Step 5. Inspect the generated input file
Open the generated file:
nano scf.in


Check the following:
- Atomic positions
- Lattice parameters
- Number of atoms
- Atomic species
- Pseudopotential filenames
- K-point mesh
- Plane-wave energy cutoffs
- Calculation type
- QE pseudo_dir
Make sure the pseudo_dir written inside the input file points to the correct location from the directory where you will run Quantum ESPRESSO.
9. Selecting calculation types
The default launcher uses SCF.

To select another calculation type, use the options supported by your generator.

For example, if your script supports the --calc option:
qe-input laaln.cif --calc scf


qe-input laaln.cif --calc nscf


qe-input laaln.cif --calc bands


qe-input laaln.cif --calc relax


qe-input laaln.cif --calc md


qe-input laaln.cif --calc vc-relax


qe-input laaln.cif --calc vc-md


The exact supported calculation names and additional arguments depend on the version of qe_master_input.py you are using. Always check:
qe-input --help


PART V — PSEUDOPOTENTIALS
10. Downloading and selecting pseudopotentials
Quantum ESPRESSO requires pseudopotential files for the chemical elements in your structure.

Pseudopotentials generally have the .UPF extension.

Popular sources include:
- SSSP Efficiency and Precision libraries
- PseudoDojo
- Quantum ESPRESSO official pseudopotential resources
Choose pseudopotentials carefully.

Check:
1. Exchange-correlation functional (for example, PBE).
2. Valence electron configuration.
3. Relativistic treatment.
4. Recommended wavefunction cutoff.
5. Recommended charge-density cutoff.
The generator can identify pseudopotential files using element names, but finding a file does not guarantee that the pseudopotential is scientifically appropriate.

If multiple pseudopotentials are available for the same element, check which one the generator selects. If it reports multiple matches, do not assume that its automatically selected file is the best one.

For reproducible calculations, keep only the intended pseudopotential for each element in the selected directory.
PART VI — TROUBLESHOOTING
11. Common problems and solutions
Problem 1. qe-input: command not found
Possible reason:

The launcher directory is not in PATH.

On Linux, macOS or WSL2:
export PATH="$HOME/bin:$PATH"


On Arrhenius, check your .bashrc configuration:
source ~/.bashrc


Then check:
which qe-input


Problem 2. Python module not found
Example:
ModuleNotFoundError: No module named 'pymatgen'


Activate your virtual environment:
source qe-env/bin/activate


Or on Arrhenius:
source "$SOFTWARE/python/qe-python-env/bin/activate"


Install the missing package:
python -m pip install pymatgen spglib


Problem 3. Permission denied
Make the launcher executable:
chmod +x ~/bin/qe-input


On Arrhenius:
chmod +x "$SOFTWARE/bin/qe-input"


Problem 4. Pseudopotential not found
Check the directory:
ls pseudo/


Check the filenames and ensure that the required UPF files are present.

Specify the directory explicitly:
qe-input laaln.cif --pseudo-dir ./pseudo


Problem 5. Incorrect Python version
Check:
python --version


If the Python version is unsuitable, load a supported Python module or install a compatible version.
Problem 6. The generator works, but Quantum ESPRESSO does not run
Remember that the generator only creates QE input files.

You must separately have:
- Quantum ESPRESSO installed.
- A working pw.x executable.
- Valid pseudopotential files.
- Correct input parameters.
- Appropriate computational resources.
On HPC systems, also check your job submission script and scheduler configuration.
Problem 7. Arrhenius command works in one terminal but not another
Check whether the .bashrc configuration is correct:
cat ~/.bashrc


Check:
echo "$PATH"


Apply your configuration:
source ~/.bashrc


If you use a different shell, such as Zsh, configure its corresponding startup file instead.
PART VII — IMPORTANT NOTES
12. Scientific considerations
The QE Input Generator is designed to simplify the preparation of Quantum ESPRESSO input files.

However, automatically generated input files should always be inspected before running calculations.

In particular:
- Verify the crystal structure.
- Check the lattice parameters and atomic positions.
- Verify pseudopotential selection.
- Check energy cutoffs.
- Check k-point meshes.
- Confirm the calculation type.
- Check convergence settings.
- Verify the QE pseudo_dir path.
The appropriate computational settings depend on your material, pseudopotentials and scientific objectives.

The generator does not replace scientific validation.
13. Operating system compatibility
Platform	Installation method	Command availability
Windows	WSL2 + Ubuntu	qe-input
macOS Intel	Python virtual environment	qe-input
macOS Apple Silicon	Python virtual environment	qe-input
Ubuntu Linux	Python virtual environment	qe-input
Debian Linux	Python virtual environment	qe-input
Fedora Linux	Python virtual environment	qe-input
General HPC	Python module + virtual environment	qe-input
NAISS Arrhenius	Python module + personal virtual environment	qe-input
PART VIII — QUICK START
14. Quick installation summary
For Linux, macOS or WSL2, the basic installation is:
mkdir -p ~/qe-input-generator
cd ~/qe-input-generator


Copy qe_master_input.py into this directory.

Create the environment:
python3 -m venv qe-env
source qe-env/bin/activate


Install dependencies:
python -m pip install --upgrade pip
python -m pip install pymatgen spglib


Create the launcher:
mkdir -p ~/bin
nano ~/bin/qe-input


Paste:
#!/usr/bin/env bash

SCRIPT="$HOME/qe-input-generator/qe_master_input.py"
PYTHON="$HOME/qe-input-generator/qe-env/bin/python"

exec "$PYTHON" "$SCRIPT" \
    --engine qe \
    --calc scf \
    --pseudo-dir . \
    --outdir . \
    "$@"


Make executable:
chmod +x ~/bin/qe-input


Add to PATH:
echo 'export PATH="$HOME/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc


Check:
qe-input --help


Generate an input:
qe-input laaln.cif


PART IX — PROJECT AND CONTRIBUTIONS
15. Project files
The repository should contain at least:
qe-input-generator/
│
├── README.md
├── qe_master_input.py
├── LICENSE
└── .gitignore


If you include example files, you can organize them as:
qe-input-generator/
│
├── README.md
├── qe_master_input.py
├── LICENSE
├── examples/
│   ├── laaln.cif
│   └── pseudo/
└── .gitignore


Do not upload copyrighted pseudopotential files unless their licences explicitly allow redistribution.
16. Contributions
Contributions, suggestions and bug reports are welcome.

If you find a problem:
1. Open an issue in the GitHub repository.
2. Describe your operating system or HPC environment.
3. Include the command you executed.
4. Include the error message.
5. Provide a minimal example CIF file if possible.
Please do not upload private account information, passwords or sensitive HPC configuration files.
17. Final note
This project aims to make the preparation of Quantum ESPRESSO input files easier for researchers, students and beginners in computational materials science.

Whether you use a personal laptop, desktop computer, university workstation or supercomputer, the goal is to provide a simple and consistent way to generate QE input files from CIF structures.

Thank you for using the QE Input Generator!
