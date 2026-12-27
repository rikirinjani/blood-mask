USE `old`;
CREATE TABLE `t` (`id` int PRIMARY KEY, `v` int, CHECK (`v` > 0));
INSERT INTO `t` VALUES (1,7);
