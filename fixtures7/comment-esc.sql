USE `synthetic`;
CREATE TABLE `t` (`email` varchar(255) COLLATE utf8mb4_general_ci COMMENT 'call \'a@example.test\'') ENGINE=InnoDB;
INSERT INTO `t` VALUES ('a@example.test');
