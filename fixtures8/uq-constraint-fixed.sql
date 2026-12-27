USE `synthetic`;
CREATE TABLE `t` (`id` int, `phone` bigint, CONSTRAINT `uq_p` UNIQUE (`phone`)) ENGINE=InnoDB;
INSERT INTO `t` VALUES (1,111),(2,222);
