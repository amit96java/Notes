cd C:\Guru\Avexa\tools
docker-compose up -d

<Testing-Location>

Add these findings in below location and file name should be meaningfull and content should be easy to read
because these content will be read by fresher . Also add example.

C:\Guru\Notes\Avexa-Notes\feature-docs
</Testing-Location>


<project-location>
mdm location: C:\Guru\Avexa\mnh.mdm.api
hes location: C:\Guru\Avexa\mnh.ami_metering_hes.api
edg location: C:\Guru\Avexa\mnh.ami_edge.api
simulator location: C:\Guru\Avexa\mnh.meter.simulator
security api location: C:\Guru\Avexa\mnh.security.api
</project-location>




<coding-rules>
0) Do no do over-engineering and apply below coding rules only on new code
1) Single method should not be very large.
2) Check for code smells.
3) Method Cognitive Complexity should not be more than 15.
4) Define a constant instead of duplicating any string more than 2 times in new code.
5) No unused method and variable should be available.
7) Unit test should cover positive and negative scenarios and test coverage on new code should more than 85%.
8) No unused imports should be available.
9) Code should be safe with Multithread.
10) Do not create new deprecated method.
11) If there is any collection than check it should not immutable, always use mutable collection.
12) If Test file is already available for the target class than don't create new test file, add new test cases in same existing file.
13) If any method updated than its method comments as per updated functionality.
14) Method should not have more than 7 parameters.
15) If there is batch operation in database than also verify batch or single which is best for performance.
16) Data coming from HTTP request should be sanitized first before implementation.
17) Null Pointer handling.
18) Single file should have single responsibility.
19) Code should be loose coupling.
20) If any string has been used more than 2 time than create a variable and use it.
21) Logs should be clear, so it should be useful during debugging.
22) If any collection has been created then make sure there should be valid cleanup logic to avoid memory error.
23) When multiple dependent operations—such as MongoDB updates, Kafka publishing, and related processing—must succeed together, handle them atomically to preserve data integrity and consistency.
24) Code should be easy to read, single method should be very large.
25) Docker-dependent tests skip when Docker is unavailable on Jenkins.
</coding-rules>

<branch-rule>
1) base branch should be dev (take latest pull from origin dev branch)
2) create new branch from dev branch with branch name should be meaningfull and short and start with AP-
</branch-rule>

<docs>
1) Update one task-related MD file in parallel, not after completing the task, so if session closed or new terminal open then AI can take the reference of what achieved and what left.

   File name pattern should be:
   {{repo-name}}-{{issue-short-name}}.md

   Location:
   C:\Guru\Avexa\my_jiras

2) If MD file already existed, then update the MD file.
</docs>