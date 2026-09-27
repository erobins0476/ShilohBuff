import subprocess
import os

basePath = r"C:\Users\Student\OneDrive\Desktop\TTU\F26\Micro_Lab\voiceAssistant"

piperPath = os.path.join(basePath, "piper", "piper_windows_amd64", "piper", "piper.exe")
modelPath = os.path.join(basePath, "piper", "en_US-lessac-medium.onnx")
outputPath = os.path.join(basePath, "output.wav")

speechMessage = "Don't be a hero...I have a gun"

command = f'"{piperPath}" --model "{modelPath}" --output_file "{outputPath}"'
process = subprocess.Popen(command, shell=True, stdin=subprocess.PIPE)
process.communicate(input=speechMessage.encode('utf-8'))

os.system(f'start {outputPath}')

# import subprocess
# import os

# basePath = r"C:\Users\Student\OneDrive\Desktop\TTU\F26\Micro_Lab\voiceAssistant"
# piperPath = os.path.join(basePath, "piper", "piper_windows_amd64", "piper", "piper.exe")
# modelPath = os.path.join(basePath, "en_US-lessac-medium.onnx")
# outputPath = os.path.join(basePath, "output.wav")

# def speak(text):
#     command = f'"{piperPath}" --model "{modelPath}" --output_file "{outputPath}"'
#     process = subprocess.Popen(command, shell=True, stdin=subprocess.PIPE)
#     process.communicate(input=text.encode('utf-8'))
#     os.system(f'start {outputPath}')