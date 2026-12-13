Hey i'm using expo go server to create the apk and i'm using free account where i can create only 15 apks.

because i have already used free quota and now i'm going to use difference account for apk creation. 
please update required files

and below command i'm using to create the apk:

python C:\Guru\Notes\others\daily_usefull_commands\script\build_android_rename.py -n `
    "vehicle-app-android" `
    -d "C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend-driver-app" `
    -b master


supported commands:

eas whoami


eas init --account manjil2toe --non-interactive











For browser-based Expo authentication, use the EAS CLI which supports web redirect login:



npx eas-cli login
This opens your browser for OAuth-based authentication instead of prompting for username/password in the terminal.

If you want to use expo login specifically with SSO/browser flow:



npx expo login --sso
If EAS CLI isn't installed:



npm install -g eas-cli
eas login
The eas login command is the p