USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `doc` text) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna','{"t":"\\ud83d\\ude00Anna"}');
