## vehicle app: (to test with apk no need to push the code to github)

### without name
python C:\Guru\Notes\others\daily_usefull_commands\script\build_android.py -d "C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend-driver-app" -b test

### with name
python C:\Guru\Notes\others\daily_usefull_commands\script\build_android_rename.py -n `
    "vehicle-app-android" `
    -d "C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend-driver-app" `
    -b master


## user app: (to test with apk no need to push the code to github)

### without name
python C:\Guru\Notes\others\daily_usefull_commands\script\build_android.py -d "C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend\transfer-frontend" -b main

### with name
python C:\Guru\Notes\others\daily_usefull_commands\script\build_android_rename.py -n `
    "user-app-android" `
    -d "C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend\transfer-frontend" `
    -b test


## vehicle app build abb file:
Increment the Android versionCode in app.json before I build the AAB. 
Current file is at C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend-driver-app\app.json. 
Just bump android.versionCode by 1 and confirm the new value.

> eas build -p android --profile production  


## user app build abb file:
Increment the Android versionCode in app.json before I build the AAB. 
Current file is at  C:\Guru\Aprojects\ACombineProject\vehicle-transfer\transfer-frontend\transfer-frontend\app.json. 
Just bump android.versionCode by 1 and confirm the new value.
and make sure it should use production urls.

> eas build -p android --profile production

eas account:usage
## daily fetch

python C:\Guru\Notes\others\git_branch_info.py

user app:

<GITHUB_TOKEN_REDACTED>



## other command:

npx expo install

npx expo start --clear --lan

