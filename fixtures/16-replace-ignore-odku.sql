CREATE TABLE `t` (`id` int PRIMARY KEY, `email` varchar(255), `n` int);
REPLACE INTO `t` VALUES (1,'a@example.invalid',1);
INSERT IGNORE INTO `t` VALUES (2,'b@example.invalid',2);
INSERT INTO `t` VALUES (1,'c@example.invalid',3) ON DUPLICATE KEY UPDATE `email`=VALUES(`email`),`n`=`n`+1,`id`=1;
