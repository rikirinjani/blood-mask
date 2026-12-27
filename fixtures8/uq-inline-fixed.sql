USE `synthetic`;
CREATE TABLE `t` (`id` int, `phone` bigint UNIQUE) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,111),(2,222);
