CREATE TABLE `synthetic`.`t` (`id` int, `v` varchar(20));
INSERT INTO `synthetic`.`t` SET `id`=1,`v`='set form';
INSERT `t` VALUE (2,'singular, no INTO');
INSERT LOW_PRIORITY IGNORE INTO `t` VALUES (3,'modifiers');
